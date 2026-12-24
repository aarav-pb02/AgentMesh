"""Bounded subprocess adapters for documented coding-agent CLI interfaces."""
import asyncio
import json
import os
import re
import signal
from tempfile import TemporaryDirectory
from dataclasses import dataclass
from pathlib import Path
from time import monotonic
from pydantic import ValidationError

from connector.changes import FileProposal, write_proposal

CONTROL = re.compile(r"[\x00-\x08\x0b-\x1f\x7f]")


@dataclass
class Result:
    summary: str
    input_tokens: int | None = None
    output_tokens: int | None = None
    cost_usd: float | None = None


class AdapterError(Exception):
    def __init__(self, reason, detail):
        super().__init__(detail)
        self.reason = reason


class ManualAdapter:
    async def run(self, prompt, workspace, *, progress=None):
        return Result(prompt)


class MockAdapter:
    async def run(self, prompt, workspace, *, progress=None):
        await asyncio.sleep(0.2)
        return Result("Simulated implementation and verification completed.")


def classify(value):
    value = value.lower()
    patterns = (
        ("quota", ("insufficient_quota", "usage_limit_reached", "usage limit", "quota exceeded")),
        ("budget", ("budget limit reached", "error_max_budget_usd")),
        ("authentication", ("not logged in", "authentication failed", "authentication required", "auth_required", "invalid api key", "unauthorized", "401")),
        ("rate_limit", ("rate limit", "rate_limit", "429", "too many requests")),
        ("network_failure", ("econnrefused", "connection reset", "name resolution", "network error")),
        ("service_failure", ("overloaded", "service unavailable", "internal server error", "503")),
    )
    return next((reason for reason, markers in patterns if any(marker in value for marker in markers)), "provider_error")


async def stop_process(process):
    if process.returncode is not None:
        return
    if os.name == "nt":
        try:
            killer = await asyncio.create_subprocess_exec(
                "taskkill.exe", "/PID", str(process.pid), "/T", "/F",
                stdout=asyncio.subprocess.DEVNULL, stderr=asyncio.subprocess.DEVNULL,
            )
            async with asyncio.timeout(4):
                await killer.wait()
        except (TimeoutError, OSError):
            pass
    else:
        try:
            os.killpg(process.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
    if process.returncode is None:
        try:
            process.kill()
        except ProcessLookupError:
            pass


class JsonStreamAdapter:
    name = "Provider"

    def __init__(self, executable, model="", timeout=900):
        self.command = (executable,) if isinstance(executable, (str, Path)) else tuple(executable)
        self.model = model
        self.timeout = timeout

    def arguments(self):
        raise NotImplementedError

    def consume(self, event, state):
        raise NotImplementedError

    def encode_prompt(self, prompt):
        return prompt.encode("utf-8")

    async def run(self, prompt, workspace, *, progress=None):
        if workspace is None:
            raise AdapterError("process_crash", f"{self.name} requires an isolated local Git worktree.")
        env = {key: value for key, value in os.environ.items() if not key.upper().startswith("AGENTMESH_")}
        try:
            process = await asyncio.create_subprocess_exec(
                *self.command, *self.arguments(), cwd=workspace, env=env,
                stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE, limit=1024 * 1024, start_new_session=os.name != "nt",
            )
        except OSError as error:
            raise AdapterError("process_crash", f"Unable to launch the local {self.name} CLI.") from error

        async def tail_stderr():
            tail = b""
            while chunk := await process.stderr.read(4096):
                tail = (tail + chunk)[-8192:]
            return tail.decode("utf-8", "replace")

        stderr = asyncio.create_task(tail_stderr())
        state = {"summary": "", "usage": {}, "failure": "", "cost": None}
        last_progress = monotonic() - 10
        try:
            async with asyncio.timeout(self.timeout):
                process.stdin.write(self.encode_prompt(prompt))
                await process.stdin.drain()
                process.stdin.close()
                async for line in process.stdout:
                    try:
                        event = json.loads(line)
                    except ValueError:
                        continue
                    if not isinstance(event, dict):
                        continue
                    milestone = self.consume(event, state)
                    if milestone and progress and monotonic() - last_progress >= 10:
                        await progress(milestone)
                        last_progress = monotonic()
                code = await process.wait()
                diagnostic = await stderr
        except TimeoutError as error:
            raise AdapterError("process_crash", "The local execution time limit expired.") from error
        except (OSError, ValueError) as error:
            raise AdapterError("process_crash", "The provider stream ended unexpectedly.") from error
        finally:
            if process.returncode is None:
                await stop_process(process)
                try:
                    async with asyncio.timeout(5):
                        await asyncio.gather(process.stdout.read(), process.wait(), return_exceptions=True)
                except TimeoutError:
                    pass
            stderr.cancel()
            await asyncio.gather(stderr, return_exceptions=True)
        if code or state["failure"]:
            reason = classify(state["failure"] + diagnostic)
            raise AdapterError(reason, f"{self.name} reported {reason.replace('_', ' ')}. Check its local session.")
        if not state["summary"]:
            raise AdapterError("provider_error", f"{self.name} returned no final agent message.")
        usage = state["usage"] if isinstance(state["usage"], dict) else {}
        counts = [usage.get(field) for field in ("input_tokens", "output_tokens")]
        return Result(CONTROL.sub("", state["summary"]), *counts, state["cost"])


class CodexAdapter(JsonStreamAdapter):
    name = "Codex"

    def __init__(self, executable, model="", timeout=900, *, read_only=False, schema=None):
        super().__init__(executable, model, timeout)
        self.sandbox = "read-only" if read_only else "workspace-write"
        self.schema = schema
        self.no_subagents = False

    async def run(self, prompt, workspace, *, progress=None):
        from connector.codex_runtime import run_codex
        return await run_codex(self, prompt, workspace, progress=progress)

    def arguments(self):
        options = ["--model", self.model] if self.model else []
        if self.schema is not None:
            options.extend(("--output-schema", str(self.schema)))
        # Use the same authorized user configuration as an independent CLI run.
        # Sandbox and noninteractive approval policy remain explicit overrides.
        features = ["--no-subagents"] if self.no_subagents else []
        return ["-a", "never", "exec", "--json", "--sandbox", self.sandbox,
                "--ephemeral", *features, *options, "-"]

    def consume(self, event, state):
        kind = event.get("type")
        item = event.get("item") if isinstance(event.get("item"), dict) else {}
        if kind == "item.completed":
            if item.get("type") == "agent_message":
                text = item.get("text", "")
                if not isinstance(text, str):
                    state["failure"] = "Codex returned a non-text final agent message."
                    state["terminal_failure"] = True
                elif self.schema is not None and len(text) > 400000:
                    state["failure"] = "Codex structured output exceeds the local size limit."
                    state["terminal_failure"] = True
                else:
                    state["summary"] = text if self.schema is not None else text[:6000]
            elif item.get("type") in {"file_change", "command_execution"}:
                return "Codex completed a workspace operation."
        elif kind == "turn.completed":
            state["usage"] = event.get("usage", {})
            state["completed"] = True
            if not state.get("terminal_failure"):
                state["failure"] = ""  # A recovered stream error is not a failed turn.
        elif kind in {"error", "turn.failed"}:
            from connector.codex_runtime import redact
            error = event.get("error") or event.get("message") or "Unspecified Codex error."
            state["failure"] = redact(error.get("message", error) if isinstance(error, dict) else error)
            if kind == "turn.failed":
                state["terminal_failure"] = True


class CodexFilesAdapter(CodexAdapter):
    """Keep provider tools read-only and apply validated proposals locally."""

    async def run(self, prompt, workspace, *, progress=None):
        if workspace is None:
            raise AdapterError("process_crash", "A local worktree is required to apply proposed files.")
        with TemporaryDirectory(prefix="agentmesh-schema-") as directory:
            schema = Path(directory) / "files.json"
            schema.write_text(json.dumps(FileProposal.model_json_schema()), encoding="utf-8")
            provider = CodexAdapter(self.command, self.model, self.timeout, read_only=True, schema=schema)
            result = await provider.run(
                "Return complete UTF-8 file contents as JSON using the response schema. "
                "Do not call tools to write files, execute commands, or inspect credentials. "
                "AgentMesh will apply the proposed relative paths inside the assigned worktree. "
                "If you cannot complete the work from the context, set blocked=true. "
                "Use a short summary and include only requested files.\n\n" + prompt,
                workspace, progress=progress,
            )
        try:
            proposal = FileProposal.model_validate_json(result.summary)
        except ValidationError as error:
            from connector.codex_runtime import failure
            fields = "; ".join(f"{'.'.join(map(str, item['loc']))}: {item['type']}"
                               for item in error.errors(include_input=False)[:6])
            raise failure("provider_error", "structured output", "Invalid file proposal: " + fields,
                          command=self.command, workspace=workspace, prompt=prompt) from None
        if proposal.blocked:
            from connector.codex_runtime import failure
            raise failure("provider_error", "structured output", "Task blocked: " + proposal.summary,
                          command=self.command, workspace=workspace, prompt=prompt)
        if not proposal.files:
            raise AdapterError("provider_error", "Codex returned no file changes. Use native or assisted mode for review-only tasks.")
        if progress:
            await progress("Structured proposal received; checking the assignment before applying files.")
        write_proposal(workspace, proposal)
        return Result(proposal.summary, result.input_tokens, result.output_tokens, result.cost_usd)


class ClaudeAdapter(JsonStreamAdapter):
    name = "Claude Code"

    def __init__(self, executable, model="", timeout=900, *, budget_usd=None, read_only=False, schema=None):
        super().__init__(executable, model, timeout)
        self.budget_usd = budget_usd
        self.read_only = read_only
        self.schema = schema

    def arguments(self):
        options = ["--model", self.model] if self.model else []
        if self.budget_usd is not None:
            options.extend(("--max-budget-usd", str(self.budget_usd)))
        if self.schema is not None:
            options.extend(("--json-schema", Path(self.schema).read_text(encoding="utf-8")))
        permission = "plan" if self.read_only else "acceptEdits"
        tools = "Read,Glob,Grep" if self.read_only else "Read,Edit,Write,Glob,Grep"
        return ["-p", "--output-format", "stream-json", "--verbose", "--permission-mode", permission,
                "--tools", tools, "--strict-mcp-config",
                "--settings", '{"disableAllHooks":true}', "--no-session-persistence", *options]

    def consume(self, event, state):
        if event.get("type") == "result":
            structured = event.get("structured_output")
            state["summary"] = (json.dumps(structured)[:64000] if self.schema is not None and structured is not None
                                else str(event.get("result") or "")[:6000])
            state["usage"] = event.get("usage", {})
            state["cost"] = event.get("total_cost_usd")
            if event.get("is_error") or event.get("subtype") != "success":
                state["failure"] = str(event.get("subtype")) + " " + state["summary"][:4096]
        elif event.get("type") == "assistant":
            blocks = (event.get("message") or {}).get("content") or []
            if any(isinstance(block, dict) and block.get("type") == "tool_use" for block in blocks):
                return "Claude Code requested a workspace operation."


class AntigravityAdapter(JsonStreamAdapter):
    name = "Google Antigravity"

    def arguments(self):
        return ["acp", "--stdio", "--sandbox"]

    async def run(self, prompt, workspace, *, progress=None, permission=None):
        from connector.acp import run_acp
        return await run_acp(self, prompt, workspace, progress=progress, permission=permission)


ADAPTERS = {"codex": CodexAdapter, "claude": ClaudeAdapter, "antigravity": AntigravityAdapter}
