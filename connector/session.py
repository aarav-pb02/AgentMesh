"""Multiplex local workers on one persistent AgentMesh connection."""
import asyncio
import json
import re
from time import monotonic
from urllib.parse import urlsplit
from uuid import uuid4

from websockets.asyncio.client import connect
from websockets.exceptions import WebSocketException

from backend.scheduler import ACTIVE
from connector.adapters import ADAPTERS, AdapterError, ClaudeAdapter, CodexFilesAdapter, ManualAdapter, MockAdapter
from connector.mail import KINDS, inbox_prompt, parse_outbox
from connector.workspace import WorkspaceError


class ConnectorError(Exception):
    def __init__(self, message, *, retryable=True):
        super().__init__(message)
        self.retryable = retryable


class DeviceConnector:
    def __init__(self, url, key, config, worktrees=None, executables=None, display=print, heartbeat=10):
        self.url, self.key, self.config = url, key, config
        self.worktrees, self.executables, self.display = worktrees, executables or {}, display
        self.heartbeat = heartbeat
        self.socket = None
        self.pending = {}
        self.runs = {}
        self.assignments = {}
        self.workspaces = {}
        self.agents = {agent["id"]: agent for agent in config["agents"]}
        self.last_sequence = 0
        self.snapshot = {}
        self.inbox = {}
        self.ready = False
        self.authenticated = None
        self.interactive_permissions = False
        self.permissions = {}

    async def request_permission(self, tool, options):
        if not self.interactive_permissions:
            return None  # Headless connectors cannot grant permissions.
        allowed = [item for item in options if item.get("kind") == "allow_once"]
        if not allowed:
            return None
        token = str(uuid4())
        future = asyncio.get_running_loop().create_future()
        self.permissions[token] = (future, allowed[0]["optionId"])
        details = json.dumps(tool, ensure_ascii=True).replace(self.key, "[redacted]")
        if len(details) > 6000:
            self.permissions.pop(token, None)
            future.cancel()
            self.display("Antigravity permission denied: operation is too large to review here.")
            return None
        self.display(f"Antigravity permission {token}: {details}")
        self.display(f"Review the operation locally. /approve {token} grants once; /deny {token} rejects. Expires in 120 seconds.")
        try:
            async with asyncio.timeout(120):
                return await future
        except TimeoutError:
            return None
        finally:
            self.permissions.pop(token, None)
            future.cancel()

    def decide_permission(self, token, approved):
        entry = self.permissions.get(token)
        if entry is None or entry[0].done():
            raise ConnectorError("Permission request expired or does not exist.")
        entry[0].set_result(entry[1] if approved else None)

    async def command(self, kind, payload):
        if self.socket is None:
            raise ConnectorError("Waiting for the host connection.")
        identifier = str(uuid4())
        future = asyncio.get_running_loop().create_future()
        self.pending[identifier] = future
        try:
            await self.socket.send(json.dumps({"type": kind, "data": payload, "request_id": identifier}))
            async with asyncio.timeout(6):
                await future
        except (WebSocketException, OSError, TimeoutError):
            raise ConnectorError("The host did not acknowledge the command.") from None
        finally:
            self.pending.pop(identifier, None)
            future.cancel()

    async def run(self):
        delay = 1
        while True:
            start = monotonic()
            reader = None
            pulse = None
            try:
                async with connect(self.url, proxy=None, max_size=4_000_000, open_timeout=5, close_timeout=2) as socket:
                    self.socket = socket
                    self.authenticated = asyncio.get_running_loop().create_future()
                    await socket.send(json.dumps({"key": self.key, "after": self.last_sequence}))
                    reader = asyncio.create_task(self._listen(socket))
                    try:
                        async with asyncio.timeout(8):
                            await asyncio.shield(self.authenticated)
                    except TimeoutError:
                        raise ConnectorError("Authentication timed out. Check the host address and project ID.") from None
                    await self.command("register", self.config)
                    self.ready = True
                    self.display(f"Connected. Registered {len(self.agents)} local worker(s).")
                    pulse = asyncio.create_task(self._heartbeat())
                    done, _ = await asyncio.wait((reader, pulse), return_when=asyncio.FIRST_COMPLETED)
                    for job in done:
                        job.result()
            except (ConnectorError, WebSocketException, TimeoutError, OSError) as error:
                reason = str(error).replace(self.key, "[redacted]") if self.key else str(error)
                reason = re.sub(r"[\x00-\x1f\x7f]", " ", reason)[:500]
                self.display(f"Connection interrupted ({type(error).__name__}): {reason}")
                if isinstance(error, ConnectorError) and not error.retryable:
                    self.display("Connection stopped. Correct the reported configuration or key, then reconnect.")
                    return
            finally:
                self.ready, self.socket = False, None
                jobs = [job for job in (reader, pulse, *self.runs.values()) if job is not None]
                for job in jobs:
                    job.cancel()
                await asyncio.gather(*jobs, return_exceptions=True)
                self.runs.clear()
                self.assignments.clear()
                self.workspaces.clear()
                if self.authenticated is not None:
                    if self.authenticated.done() and not self.authenticated.cancelled():
                        self.authenticated.exception()
                    else:
                        self.authenticated.cancel()
            if monotonic() - start >= 15:
                delay = 1
            self.display(f"Reconnecting in {delay}s.")
            await asyncio.sleep(delay)
            delay = min(30, delay * 2)

    async def _heartbeat(self):
        while True:
            await self.command("heartbeat", {"agent_ids": list(self.agents)})
            await asyncio.sleep(self.heartbeat)

    async def _listen(self, socket):
        try:
            await self._receive_messages(socket)
        finally:
            code = socket.close_code
            message = ("Authentication rejected. Use the connector key for this project and participant; "
                       "deployment tokens and invitation keys cannot authenticate a connector.") if code == 1008 else (
                       f"WebSocket closed (code {code or 'unknown'}). Check the host and server logs.")
            for future in [self.authenticated, *self.pending.values()]:
                if future is not None and not future.done():
                    future.set_exception(ConnectorError(message, retryable=code != 1008))

    async def _receive_messages(self, socket):
        async for raw in socket:
            envelope = json.loads(raw)
            if envelope["type"] in {"snapshot", "authenticated"} and self.authenticated is not None and not self.authenticated.done():
                self.authenticated.set_result(None)
            if envelope["type"] == "snapshot":
                self.snapshot = envelope["data"]
                if self.ready:
                    self._sync(self.snapshot)
            elif envelope["type"] == "replay":
                self._messages(envelope["data"], self.snapshot)
            else:
                future = self.pending.get(envelope.get("request_id"))
                if envelope["type"] == "error" and not envelope.get("request_id"):
                    future = self.authenticated
                if future is not None and not future.done():
                    if envelope["type"] == "error":
                        code = envelope.get("code")
                        detail = (f"[{code}] " if code else "") + envelope["error"]
                        future.set_exception(ConnectorError(detail, retryable=not envelope.get("fatal", False)))
                    else:
                        future.set_result(None)

    def _sync(self, snapshot):
        self._messages(snapshot["events"], snapshot)
        fresh = {task["agent_id"]: task for task in snapshot["tasks"]
                 if task["status"] in ACTIVE and task["agent_id"] in self.agents and task.get("handoff")}
        for agent_id, old in self.assignments.items():
            new = fresh.get(agent_id)
            if new is None or (old["id"], old["version"]) != (new["id"], new["version"]):
                self.display(f"Assignment closed for {self.agents[agent_id]['name']}. Local workspace retained.")
                job = self.runs.pop(agent_id, None)
                if job:
                    job.cancel()
                self.workspaces.pop(agent_id, None)
        for identifier, task in fresh.items():
            old = self.assignments.get(identifier)
            if old is None or (old["id"], old["version"]) != (task["id"], task["version"]):
                self.runs[identifier] = asyncio.create_task(self._execute(identifier, task))
        self.assignments = fresh

    def _messages(self, events, snapshot):
        for event in events:
            if event["seq"] <= self.last_sequence:
                continue
            self.last_sequence = event["seq"]
            if event["type"] in KINDS:
                targets = [event["recipient_id"]] if event.get("recipient_id") else list(self.agents)
                for identifier in targets:
                    if identifier in self.agents and identifier != event.get("sender_id"):
                        messages = self.inbox.setdefault(identifier, [])
                        messages.append(event)
                        del messages[:-12]
                names = {agent["id"]: agent["name"] for agent in snapshot.get("agents", [])}
                sender = names.get(event.get("sender_id"), "Worker")
                self.display(f"[{event['type']}] {sender} · {event['text']}")

    def _assignment(self, identifier, task):
        return dict(agent_id=identifier, task_id=task["id"], version=task["version"])

    async def _execute(self, identifier, task):
        agent = self.agents[identifier]
        mode = agent["mode"]
        path = None
        self.display(f"Assignment v{task['version']} for {agent['name']} · {task['title']}")
        try:
            if self.worktrees:
                path = await self.worktrees.prepare(task)
                self.workspaces[identifier] = path
                self.display(f"Workspace {path}")
            if mode in {"manual", "assisted"}:
                result = await ManualAdapter().run(task["handoff"], path)
                self.display(result.summary)
                return
            if mode == "mock":
                adapter = MockAdapter()
            else:
                executable = self.executables.get(mode)
                if not executable:
                    raise AdapterError("process_crash", "The configured provider executable is unavailable.")
                kind = CodexFilesAdapter if mode == "codex" and agent.get("execution") == "propose_files" else ADAPTERS[mode]
                options = {"budget_usd": task.get("provider_budget_usd")} if kind is ClaudeAdapter else {}
                adapter = kind(executable, agent.get("model", ""), **options)
                if self.worktrees is None or path is None:
                    raise WorkspaceError("Automated execution requires an authorized Git worktree.")
                await self.worktrees.verify(path, task)
                self.worktrees.claim_invocation(task)

            async def progress(milestone):
                if path:
                    await self.worktrees.verify(path, task)
                metadata = await self.worktrees.checkpoint(path) if path else {}
                await self.command("checkpoint", {
                    **self._assignment(identifier, task), **metadata, "completed": milestone,
                })

            teammates = [worker for worker in self.snapshot.get("agents", []) if worker["id"] != identifier]
            context = inbox_prompt(self.inbox.get(identifier, []), teammates)
            async def permission(tool, options):
                await self.worktrees.verify(path, task)
                decision = await self.request_permission(tool, options)
                await self.worktrees.verify(path, task)
                return decision
            result = await adapter.run(task["handoff"] + "\nIf blocked, begin your final response with AGENTMESH_BLOCKED." + context,
                                       path, progress=progress,
                                       **({"permission": permission} if mode == "antigravity" else {}))
            summary, outgoing = parse_outbox(result.summary, task["id"], task["version"])
            for message in outgoing:
                try:
                    await self.command("message", {**message, "task_id": task["id"], "sender_id": identifier})
                except ConnectorError as error:
                    self.display(f"Mailbox report: {error}")
            opening = summary.lstrip().lower()
            if opening.startswith(("agentmesh_blocked", "blocked by", "blocked:")):
                raise AdapterError("provider_error", "Provider reported that its execution was blocked.")
            metadata = await self.worktrees.checkpoint(path) if path else {}
            await self.command("complete", {
                **self._assignment(identifier, task), **metadata, "completed": summary[:3000],
                "input_tokens": result.input_tokens, "output_tokens": result.output_tokens,
                "cost_usd": result.cost_usd,
            })
        except ConnectorError as error:
            self.display(str(error))
        except (WorkspaceError, AdapterError, OSError) as error:
            self.display(str(error))
            reason = error.reason if isinstance(error, AdapterError) else "process_crash"
            try:
                await self.command("error", {**self._assignment(identifier, task), "reason": reason})
            except ConnectorError:
                self.display("Could not report the failure before the connection changed.")

    def identifier(self, label, local=True):
        agents = list(self.agents.values()) if local else self.snapshot.get("agents", [])
        matching = [agent["id"] for agent in agents if label in {agent["id"], agent["name"]}]
        if len(matching) != 1:
            raise ConnectorError("Use a unique agent name without spaces, or its full ID.")
        return matching[0]

    async def manual(self, command, label, value):
        identifier = self.identifier(label)
        if command == "/recover":
            await self.command("recover", identifier)
            return
        task = self.assignments.get(identifier)
        if command == "/block":
            using = self._assignment(identifier, task) if task else {"agent_id": identifier}
            await self.command("error", {**using, "reason": value})
        elif task is None:
            raise ConnectorError("The worker has no active assignment.")
        else:
            path = self.workspaces.get(identifier)
            if command == "/commit":
                if path is None:
                    raise ConnectorError("The worker does not have a local Git worktree.")
                metadata = await self.worktrees.commit_staged(path, value)
            else:
                metadata = await self.worktrees.checkpoint(path) if path else {}
            if command == "/link":
                url = urlsplit(value)
                if url.scheme != "https" or not url.hostname or url.username or len(value) > 350:
                    raise ConnectorError("Enter an HTTPS pull request URL.")
                metadata["pull_request"] = value
            await self.command("complete" if command == "/done" else "checkpoint", {
                **self._assignment(identifier, task), **metadata, "completed": "" if command in {"/link", "/commit"} else value,
            })
