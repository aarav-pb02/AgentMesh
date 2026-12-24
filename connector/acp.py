"""One sandboxed ACP v1 session per assignment; no automatic provider retries."""
import asyncio
import json
import math
import os
from pathlib import Path
from time import monotonic

from connector.adapters import AdapterError, CONTROL, Result, classify, stop_process


class ACPClient:
    def __init__(self, process, workspace, progress=None, permission=None):
        self.process, self.progress, self.permission = process, progress, permission
        self.workspace = Path(workspace).resolve()
        self.pending = {}
        self.counter = 0
        self.lock = asyncio.Lock()
        self.session = None
        self.summary = ""
        self.cost = None
        self.denied = False
        self.last_progress = monotonic() - 10
        self.handlers = set()
        self.closed_error = None
        self.early_updates = []

    async def send(self, value):
        async with self.lock:
            self.process.stdin.write((json.dumps(value) + "\n").encode())
            await self.process.stdin.drain()

    async def request(self, method, params):
        if self.closed_error:
            raise self.closed_error
        self.counter += 1
        identifier = self.counter
        future = asyncio.get_running_loop().create_future()
        self.pending[identifier] = future
        try:
            await self.send(dict(jsonrpc="2.0", id=identifier, method=method, params=params))
            return await future
        finally:
            self.pending.pop(identifier, None)
            future.cancel()

    async def notification(self, method, params):
        await self.send(dict(jsonrpc="2.0", method=method, params=params))

    async def permission_request(self, event):
        """Only a local, explicit allow-once decision can grant a permission."""
        params = event.get("params", {})
        outcome = {"outcome": "cancelled"}
        try:
            options = params.get("options", [])
            if params.get("sessionId") != self.session:
                raise ValueError
            for location in params.get("toolCall", {}).get("locations", []):
                path = Path(location["path"])
                if not (self.workspace / path).resolve().is_relative_to(self.workspace):
                    raise ValueError("Permission is outside the assigned workspace")
            if self.permission:
                async with asyncio.timeout(120):
                    selected = await self.permission(params.get("toolCall", {}), options)
                if any(option.get("optionId") == selected and option.get("kind") == "allow_once"
                       for option in options):
                    outcome = {"outcome": "selected", "optionId": selected}
        except (TimeoutError, ValueError, KeyError, TypeError, AttributeError):
            pass
        finally:
            if outcome["outcome"] == "cancelled":
                self.denied = True
            await self.send(dict(jsonrpc="2.0", id=event["id"], result={"outcome": outcome}))

    async def update(self, params):
        if self.session is None:
            if len(self.early_updates) >= 32:
                raise ValueError("Too many updates before session creation")
            self.early_updates.append(params)
            return
        if params.get("sessionId") != self.session:
            raise ValueError("Unexpected ACP session")
        update = params["update"]
        kind = update.get("sessionUpdate")
        if kind == "agent_message_chunk":
            content = update.get("content", {})
            if content.get("type") == "text":
                self.summary += content["text"]
                if len(self.summary) > 64000:
                    raise ValueError("ACP output limit exceeded")
        elif kind == "usage_update":
            cost = update.get("cost", {})
            amount = cost.get("amount")
            if cost.get("currency") == "USD" and type(amount) in {int, float} and math.isfinite(amount) and amount >= 0:
                self.cost = amount
        if kind in {"plan", "tool_call", "tool_call_update", "agent_message_chunk"}:
            if self.progress and monotonic() - self.last_progress >= 10:
                await self.progress("Antigravity ACP reported task progress.")
                self.last_progress = monotonic()

    async def read(self):
        error = AdapterError("process_crash", "Antigravity ACP closed before completing its response.")
        try:
            async for line in self.process.stdout:
                event = json.loads(line)
                if not isinstance(event, dict) or event.get("jsonrpc") != "2.0":
                    raise ValueError("Invalid ACP envelope")
                method = event.get("method")
                if method == "session/request_permission" and "id" in event:
                    if len(self.handlers) >= 64:
                        raise ValueError("Too many permission requests")
                    job = asyncio.create_task(self.permission_request(event))
                    self.handlers.add(job)
                    # Retain jobs until cleanup so exceptions cannot go unobserved.
                elif method is not None and "id" in event:
                    await self.send(dict(jsonrpc="2.0", id=event["id"],
                                         error={"code": -32601, "message": "Client method not supported"}))
                elif method == "session/update":
                    await self.update(event["params"])
                elif method is None and "id" in event:
                    future = self.pending.get(event["id"])
                    if future is None or future.done():
                        raise ValueError("Unexpected ACP response")
                    if "error" in event:
                        reason = classify(str(event["error"]))
                        future.set_exception(AdapterError(reason,
                            f"Antigravity ACP reported {reason.replace('_', ' ')}. Check its local CLI session."))
                    elif isinstance(event.get("result"), dict):
                        future.set_result(event["result"])
                    else:
                        raise ValueError("Invalid ACP result")
        except (ValueError, KeyError, TypeError, OSError, AttributeError):
            error = AdapterError("provider_error", "Antigravity returned an invalid or oversized ACP message.")
        except Exception as caught:
            error = caught
        finally:
            self.closed_error = error
            for future in self.pending.values():
                if not future.done():
                    future.set_exception(error)


async def run_acp(adapter, prompt, workspace, *, progress=None, permission=None):
    if workspace is None or not Path(workspace).is_dir():
        raise AdapterError("process_crash", "Antigravity requires an authorized local Git worktree.")
    if adapter.model:
        raise AdapterError("provider_error", "ACP model selection is not enabled; leave the Antigravity model field empty.")
    from connector.providers import antigravity_compatible
    if not await antigravity_compatible(adapter.command):
        raise AdapterError("process_crash", "Antigravity CLI compatibility check failed. Requires 1.6.4+ and acp --stdio --sandbox.")
    env = {key: value for key, value in os.environ.items() if not key.upper().startswith("AGENTMESH_")}
    try:
        process = await asyncio.create_subprocess_exec(
            *adapter.command, *adapter.arguments(), cwd=workspace, env=env,
            stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE, limit=1024 * 1024, start_new_session=os.name != "nt")
    except OSError as error:
        raise AdapterError("process_crash", "Unable to launch Antigravity ACP. Check the local agy executable.") from error
    client = ACPClient(process, workspace, progress, permission)
    reader = asyncio.create_task(client.read())

    async def drain_stderr():
        # Never log provider diagnostics: these can contain credentials or prompt text.
        while await process.stderr.read(4096):
            pass

    stderr = asyncio.create_task(drain_stderr())
    turn = None
    try:
        async with asyncio.timeout(adapter.timeout):
            async with asyncio.timeout(15):
                initialized = await client.request("initialize", {
                    "protocolVersion": 1, "clientCapabilities": {},
                    "clientInfo": {"name": "AgentMesh", "version": "1"}})
                if type(initialized.get("protocolVersion")) is not int or initialized["protocolVersion"] != 1:
                    raise AdapterError("provider_error", "Antigravity requires an unsupported ACP protocol version.")
                session = await client.request("session/new", {"cwd": str(Path(workspace).resolve()), "mcpServers": []})
                client.session = session.get("sessionId")
                if not isinstance(client.session, str) or not client.session:
                    raise AdapterError("provider_error", "Antigravity returned no ACP session ID.")
                for update in client.early_updates:
                    await client.update(update)
                client.early_updates.clear()
            turn = asyncio.create_task(client.request("session/prompt", {
                "sessionId": client.session, "prompt": [{"type": "text", "text": prompt}]}))
            result = await asyncio.shield(turn)
            if client.denied or any(not job.done() for job in client.handlers):
                raise AdapterError("provider_error", "Antigravity operation needs local approval. Review the connector permission request.")
            if result.get("stopReason") != "end_turn":
                raise AdapterError("provider_error", "Antigravity stopped without completing the task (cancelled, refused or generation limit).")
            if not client.summary.strip():
                raise AdapterError("provider_error", "Antigravity returned no final agent message.")
            return Result(CONTROL.sub("", client.summary), cost_usd=client.cost)
    except TimeoutError as error:
        raise AdapterError("process_crash", "Antigravity ACP execution timed out; no automatic provider retry was made.") from error
    except (OSError, ValueError) as error:
        raise AdapterError("process_crash", "Antigravity ACP transport failed.") from error
    finally:
        if turn and not turn.done() and client.session:
            try:
                async with asyncio.timeout(2):
                    await client.notification("session/cancel", {"sessionId": client.session})
                    for job in client.handlers:
                        if not job.done():
                            job.cancel()
                    await asyncio.shield(turn)
            except (TimeoutError, OSError, AdapterError):
                pass
        for job in (*client.handlers, reader, stderr, *((turn,) if turn else ())):
            job.cancel()
        await asyncio.gather(*client.handlers, reader, stderr, *((turn,) if turn else ()), return_exceptions=True)
        process.stdin.close()
        await stop_process(process)
        try:
            async with asyncio.timeout(5):
                await process.communicate()
        except (TimeoutError, OSError):
            pass
