"""No-inference Codex diagnostics: python -m connector.codex_diagnostics."""
import argparse
import asyncio
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from pydantic import ValidationError

from backend.models import RegisterDevice
from connector.adapters import AdapterError, CodexAdapter
from connector.changes import FileProposal
from connector.codex_runtime import capabilities, redact
from connector.providers import _check, resolve_tool
from connector.workspace import git, WorkspaceError


async def check(repository=None, config=None, worker=None):
    execution, model = "workspace", ""
    if config:
        try:
            profile = RegisterDevice.model_validate_json(config.read_text(encoding="utf-8-sig"))
        except ValidationError:
            raise AdapterError("provider_error", "Invalid device profile; use device.json, not a participant access file.") from None
        candidates = [agent for agent in profile.agents if agent.mode == "codex"
                      and (worker is None or worker in {agent.name, str(agent.id)})]
        if len(candidates) != 1:
            raise AdapterError("provider_error", "Select one Codex worker using --worker NAME_OR_ID.")
        execution, model = candidates[0].execution or "workspace", candidates[0].model
    command = resolve_tool("codex")
    if not command:
        raise AdapterError("process_crash", "Codex was not found. Check PATH or set AGENTMESH_CODEX_EXECUTABLE to an absolute native executable path.")
    code, output, diagnostic = await _check(command, "--version")
    if code != 0:
        raise AdapterError("process_crash", "Codex --version failed: " + redact(diagnostic or output))
    print("Executable:", redact(command[0]))
    print("Version:", redact(output.strip()))
    support = await capabilities(command)
    with TemporaryDirectory(prefix="agentmesh-codex-check-") as directory:
        schema = None
        if execution == "propose_files":
            if not support["output_schema"]:
                raise AdapterError("provider_error", "Selected Codex does not support --output-schema required for propose_files.")
            schema = Path(directory) / "files.json"
            schema.write_text(json.dumps(FileProposal.model_json_schema()), encoding="utf-8")
        adapter = CodexAdapter(command, model, read_only=execution == "propose_files", schema=schema)
        adapter.no_subagents = support["no_subagents"]
        # Parse the exact automated argument shape, without a prompt/session.
        arguments = adapter.arguments()
        code, _, diagnostic = await _check(command, *arguments[:-1], "--help")
    if code != 0:
        raise AdapterError("provider_error", "Codex rejected AgentMesh arguments: " + redact(diagnostic))
    print("Profile execution:", execution)
    print("Model:", redact(model) if model else "CLI configured default")
    print("Automated arguments accepted:", redact(json.dumps(arguments)))
    if repository:
        root = repository.resolve(strict=True)
        top = await git(root, "rev-parse", "--show-toplevel")
        await git(root, "rev-parse", "--verify", "HEAD")
        print("Authorized repository:", redact(top))
    print("Checks passed. No worker registered, no task retried, no provider prompt submitted.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repository", type=Path)
    parser.add_argument("--config", type=Path, help="Device profile, not a private access file.")
    parser.add_argument("--worker", help="Select the Codex worker name or ID in a multi-worker profile.")
    options = parser.parse_args()
    try:
        asyncio.run(check(options.repository, options.config, options.worker))
    except (AdapterError, WorkspaceError, OSError) as error:
        print(redact(error))
        raise SystemExit(1) from None


if __name__ == "__main__":
    main()
