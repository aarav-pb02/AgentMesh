"""Discover supported local provider commands without using account allowance."""
import asyncio
from dataclasses import dataclass
import json
import os
from pathlib import Path
import platform
import re
import shutil


@dataclass(frozen=True)
class Provider:
    name: str
    mode: str
    docs: str
    login: str = ""
    npm_entry: str = ""


CATALOG = {
    "codex": Provider("OpenAI Codex", "codex", "https://developers.openai.com/codex/cli/", "codex login",
                      "@openai/codex/bin/codex.js"),
    "claude": Provider("Claude Code", "claude", "https://code.claude.com/docs/en/setup", "claude auth login",
                       "@anthropic-ai/claude-code/cli.js"),
    "agy": Provider("Google Antigravity", "antigravity", "https://antigravity.google/docs/cli/getting-started/"),
    "gemini": Provider("Gemini CLI", "assisted", "https://geminicli.com/docs/get-started/installation/"),
    "opencode": Provider("OpenCode", "assisted", "https://opencode.ai/docs/cli/"),
    "ollama": Provider("Ollama", "assisted", "https://docs.ollama.com/"),
}

MODE_TO_TOOL = {profile.mode: key for key, profile in CATALOG.items() if profile.mode != "assisted"}


def resolve_codex() -> tuple[str, ...] | None:
    """Respect PATH order and resolve native/npm Codex without a command shell."""
    override = os.getenv("AGENTMESH_CODEX_EXECUTABLE")
    if override:
        path = Path(override)
        return (str(path),) if path.is_absolute() and path.is_file() and (os.name != "nt" or path.suffix.lower() == ".exe") else None
    executable = shutil.which("codex")
    if os.name != "nt":
        return (executable,) if executable else None
    executable = executable or shutil.which("codex.exe") or shutil.which("codex.cmd") or shutil.which("codex.ps1")
    if not executable:
        return None
    path = Path(executable)
    if path.suffix.lower() == ".exe":
        return (str(path),)
    if path.suffix.lower() not in {".cmd", ".ps1"}:
        return None
    entry = path.parent / "node_modules" / "@openai" / "codex" / "bin" / "codex.js"
    arch = "arm64" if platform.machine().lower() in {"arm64", "aarch64"} else "x64"
    package = f"codex-win32-{arch}"
    roots = [entry.parents[2] / package / "vendor",  # npm-hoisted optional package
             entry.parents[1] / "node_modules" / "@openai" / package / "vendor",
             entry.parents[1] / "vendor"]
    for root in roots:
        for pattern in ("*/codex/codex.exe", "*/bin/codex.exe"):
            binary = next(iter(root.glob(pattern)), None)
            if binary is not None and binary.is_file():
                return (str(binary),)
    node = shutil.which("node.exe")
    return (node, str(entry)) if node and entry.is_file() else None


def resolve_tool(name: str) -> tuple[str, ...] | None:
    if name == "codex":
        return resolve_codex()
    profile = CATALOG[name]
    if name == "agy" and os.getenv("AGENTMESH_AGY_EXECUTABLE"):
        path = Path(os.environ["AGENTMESH_AGY_EXECUTABLE"])
        if path.is_absolute() and path.is_file() and (os.name != "nt" or path.suffix.lower() == ".exe"):
            return (str(path),)
        return None
    if os.name != "nt":
        executable = shutil.which(name)
        return (executable,) if executable else None
    executable = shutil.which(name + ".exe")
    if executable:
        return (executable,)
    if name == "agy":
        # The native installer need not refresh an already-running host's PATH.
        roots = [Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData" / "Local")),
                 Path.home() / "AppData" / "Local"]
        for root in roots:
            executable = root / "agy" / "bin" / "agy.exe"
            if executable.is_file():
                return (str(executable),)
    shim = shutil.which(name + ".cmd") or shutil.which(name + ".ps1")
    if not shim:
        return None
    # Invoke the npm entry point through Node instead of putting a task prompt
    # through cmd.exe or assuming a PowerShell shim is a native executable.
    node = shutil.which("node.exe")
    if profile.npm_entry and node:
        entry = Path(shim).parent / "node_modules" / profile.npm_entry
        if name == "codex":
            arch = "arm64" if platform.machine().lower() in {"arm64", "aarch64"} else "x64"
            binary_dir = entry.parents[1] / "node_modules" / "@openai" / f"codex-win32-{arch}" / "vendor"
            binary = next(iter(binary_dir.glob("*/bin/codex.exe")), None)
            if binary is not None:
                return (str(binary),)
        if entry.is_file():
            return (node, str(entry))
    return None


async def _check(command, *args):
    process = None
    try:
        process = await asyncio.create_subprocess_exec(
            *command, *args, stdin=asyncio.subprocess.DEVNULL,
            stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE,
        )
        async with asyncio.timeout(5):
            stdout, stderr = await process.communicate()
        return process.returncode, stdout.decode("utf-8", "replace"), stderr.decode("utf-8", "replace")
    except (OSError, TimeoutError):
        return None, "", ""
    finally:
        if process and process.returncode is None:
            try:
                process.kill()
            except ProcessLookupError:
                pass
            await process.communicate()


async def inspect_provider(key):
    profile = CATALOG[key]
    command = resolve_tool(key)
    auth = "unknown"
    code, _, _ = await _check(command, "--version") if command else (None, "", "")
    installed = bool(command or shutil.which(key + ".cmd"))
    runnable = code == 0
    if runnable and key == "agy":
        runnable = await antigravity_compatible(command)
    if runnable and key == "codex":
        status, output, diagnostic = await _check(command, "login", "status")
        combined = (output + diagnostic).lower()
        if status == 0:
            auth = "signed_in"
        elif status is not None and ("not logged in" in combined or "run codex login" in combined):
            auth = "not_signed_in"
    elif runnable and key == "claude":
        status, output, _ = await _check(command, "auth", "status")
        try:
            result = json.loads(output)
            if isinstance(result, dict) and status in {0, 1}:
                auth = "signed_in" if status == 0 else "not_signed_in"
        except ValueError:
            pass
    if not installed:
        detail = "Install the provider on the worker laptop using the official instructions."
    elif not runnable:
        detail = ("Antigravity needs CLI 1.6.4+ with acp --stdio --sandbox. Run agy --version and agy acp --help locally."
                  if key == "agy" else "A launcher was found, but AgentMesh could not run its version check.")
    elif auth == "not_signed_in":
        detail = "Sign in through the provider CLI on the worker laptop."
    elif auth == "unknown":
        detail = "Check sign-in on the worker laptop. This connector does not query credentials for this tool."
    else:
        detail = "CLI and sign-in checks passed on this machine."
    return {
        "id": key, "name": profile.name, "mode": profile.mode, "installed": installed,
        "runnable": runnable, "authentication": auth, "docs": profile.docs,
        "login": profile.login, "detail": detail,
    }


async def antigravity_compatible(command):
    """Local help/version only: does not start a session or submit a prompt."""
    code, output, _ = await _check(command, "--version")
    version = re.search(r"\b(\d+)\.(\d+)\.(\d+)\b", output)
    if code != 0 or not version or tuple(map(int, version.groups())) < (1, 6, 4):
        return False
    code, output, diagnostic = await _check(command, "acp", "--help")
    help_text = output + diagnostic
    return code == 0 and "--stdio" in help_text and "--sandbox" in help_text


async def discover():
    return list(await asyncio.gather(*(inspect_provider(key) for key in CATALOG)))


def main():
    for item in asyncio.run(discover()):
        install = "available" if item["runnable"] else "launcher unavailable"
        print(f"{item['name']}: {install}, {item['authentication'].replace('_', ' ')} ({item['mode']})")


if __name__ == "__main__":
    main()
