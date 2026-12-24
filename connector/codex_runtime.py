"""Codex-only process handling and redacted, local failure diagnostics."""
import asyncio
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
from time import monotonic
from uuid import uuid4


def redact(value, prompt=""):
    text = str(value)
    if prompt:
        text = text.replace(prompt, "[prompt omitted]")
        for line in prompt.splitlines():
            if len(line.strip()) > 20:
                text = text.replace(line, "[prompt omitted]")
    for key, secret in os.environ.items():
        if len(secret) >= 8 and (key.upper().startswith("AGENTMESH_") or
                re.search(r"TOKEN|SECRET|PASSWORD|API_KEY|AUTH", key, re.I)):
            text = text.replace(secret, "[redacted]")
    text = re.sub(r"\b(?:sk-[A-Za-z0-9_-]{16,}|ghp_[A-Za-z0-9_]+|github_pat_[A-Za-z0-9_]+|AIza[A-Za-z0-9_-]+)", "[redacted]", text)
    text = re.sub(r"(?i)\bBearer\s+\S+", "Bearer [redacted]", text)
    text = re.sub(r"(?i)([\"']?(?:api[_-]?key|access[_-]?token|refresh[_-]?token|password|secret|key)[\"']?\s*[:=]\s*)(?:\"[^\"]*\"|'[^']*'|[^\s,;}]+)", r"\1[redacted]", text)
    text = re.sub(r"(https?://)([^/\s@]+@)", r"\1[redacted]@", text)
    text = re.sub(r"(https?://[^\s?#]+)[?#][^\s]*", r"\1?[redacted]", text)
    for home in {str(Path.home()), os.environ.get("USERPROFILE", ""), os.environ.get("HOME", "")}:
        if home:
            text = text.replace(home, "%USERPROFILE%")
            text = text.replace(home.replace("\\", "/"), "%USERPROFILE%")
            text = text.replace(home.replace("\\", "\\\\"), "%USERPROFILE%")
    return re.sub(r"[\x00-\x08\x0b-\x1f\x7f]", " ", text)[-2400:]


def failure(reason, stage, diagnostic, *, command=(), arguments=(), workspace=None, code=None, prompt=""):
    from connector.adapters import AdapterError
    detail = redact(diagnostic, prompt) or "No diagnostic text was returned."
    record = {"timestamp": datetime.now(timezone.utc).isoformat(), "provider": "codex",
              "stage": stage, "reason": reason, "exit_code": code,
              "executable": redact(command[0]) if command else "unavailable",
              "arguments": [redact(value) for value in arguments],
              "workspace": redact(workspace), "detail": detail}
    location = None
    try:
        private = Path.cwd() / ".agentmesh"
        if private.exists() and private.resolve() != private.absolute():
            raise OSError("Private runtime directory is linked")
        folder = private / "diagnostics"
        folder.mkdir(parents=True, exist_ok=True)
        if folder.resolve() != folder.absolute():
            raise OSError("Diagnostic directory is linked")
        location = folder / f"codex-{uuid4().hex}.json"
        # Exclusive creation: do not append to or follow an existing file/link.
        descriptor = os.open(location, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(descriptor, "w", encoding="utf-8") as stream:
            json.dump(record, stream, indent=2)
    except OSError:
        location = None
    suffix = f" Local diagnostic: {redact(location)}" if location else " Diagnostic file unavailable."
    return AdapterError(reason, f"Codex {stage} failed (exit {code if code is not None else 'unknown'}): {detail}{suffix}")


async def capabilities(command):
    """Local help only; never submits a prompt or starts a provider session."""
    from connector.providers import _check
    from connector.adapters import AdapterError
    code, output, diagnostic = await _check(command, "exec", "--help")
    if code != 0:
        raise failure("process_crash", "compatibility check", diagnostic or output, command=command, code=code)
    required = ("--json", "--sandbox", "--ephemeral")
    missing = [flag for flag in required if flag not in output]
    if missing:
        raise AdapterError("provider_error", "Codex CLI is missing required options: " + ", ".join(missing) + ". Update the PC CLI; no prompt was submitted.")
    return {"no_subagents": "--no-subagents" in output, "output_schema": "--output-schema" in output}


async def run_codex(adapter, prompt, workspace, *, progress=None):
    from connector.adapters import AdapterError, CONTROL, Result, classify, stop_process
    if workspace is None or not Path(workspace).is_dir():
        raise failure("process_crash", "workspace", "An existing authorized Git worktree is required.", command=adapter.command)
    support = await capabilities(adapter.command)
    if adapter.schema is not None and not support["output_schema"]:
        raise failure("provider_error", "compatibility check", "This Codex executable does not support --output-schema required by propose_files.", command=adapter.command)
    adapter.no_subagents = support["no_subagents"]
    arguments = adapter.arguments()
    env = {key: value for key, value in os.environ.items() if not key.upper().startswith("AGENTMESH_")}
    try:
        process = await asyncio.create_subprocess_exec(
            *adapter.command, *arguments, cwd=workspace, env=env,
            stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE, limit=1024 * 1024, start_new_session=os.name != "nt")
    except OSError as error:
        raise failure("process_crash", "launch", error, command=adapter.command, workspace=workspace) from None
    tail = ""
    async def stderr_tail():
        nonlocal tail
        async for line in process.stderr:
            tail = (tail + redact(line.decode("utf-8", "replace"), prompt) + "\n")[-8192:]
    stderr = asyncio.create_task(stderr_tail())
    state = {"summary": "", "usage": {}, "failure": "", "cost": None, "completed": False}
    last_progress = monotonic() - 10
    code = None
    try:
        async with asyncio.timeout(adapter.timeout):
            process.stdin.write(adapter.encode_prompt(prompt))
            await process.stdin.drain()
            process.stdin.close()
            async for line in process.stdout:
                try:
                    event = json.loads(line)
                except ValueError:
                    continue  # CLI notices are not final results.
                if not isinstance(event, dict):
                    continue
                milestone = adapter.consume(event, state)
                if milestone and progress and monotonic() - last_progress >= 10:
                    await progress(milestone)
                    last_progress = monotonic()
            code = await process.wait()
            await stderr
    except TimeoutError:
        raise failure("process_crash", "timeout", tail or "Local execution time limit expired.", command=adapter.command, workspace=workspace, prompt=prompt) from None
    except (OSError, ValueError, TypeError, AttributeError) as error:
        raise failure("process_crash", "stream", str(error) + "\n" + tail, command=adapter.command, workspace=workspace, prompt=prompt) from None
    finally:
        stderr.cancel()
        await asyncio.gather(stderr, return_exceptions=True)
        process.stdin.close()
        await stop_process(process)
        try:
            async with asyncio.timeout(5):
                await process.communicate()
        except (TimeoutError, OSError):
            pass
    if code or state["failure"] or not state["completed"] or not state["summary"]:
        diagnostic = state["failure"] or ("No completed Codex turn/final message.\n"
            if not state["completed"] or not state["summary"] else f"Codex exited with status {code}.")
        diagnostic += "\n" + tail
        raise failure(classify(diagnostic), "execution", diagnostic, command=adapter.command,
                      arguments=arguments, workspace=workspace, code=code, prompt=prompt)
    usage = state["usage"] if isinstance(state["usage"], dict) else {}
    counts = [value if type(value) is int and value >= 0 else None
              for value in (usage.get("input_tokens"), usage.get("output_tokens"))]
    if state["summary"].lstrip().lower().startswith(("agentmesh_blocked", "blocked by", "blocked:")):
        raise failure("provider_error", "task response", state["summary"], command=adapter.command,
                      arguments=arguments, workspace=workspace, code=code, prompt=prompt)
    return Result(CONTROL.sub("", state["summary"]), *counts)
