"""Run independent local workers on a single AgentMesh WebSocket."""
import argparse
import asyncio
from getpass import getpass
import json
import os
import re
import httpx
from websockets.exceptions import WebSocketException
from pathlib import Path
from pydantic import ValidationError
from urllib.parse import urlsplit, urlunsplit
from uuid import UUID, uuid4

from prompt_toolkit import PromptSession
from prompt_toolkit.patch_stdout import patch_stdout

from backend.models import RegisterDevice
from connector.providers import MODE_TO_TOOL, resolve_tool
from connector.session import ConnectorError, DeviceConnector
from connector.diagnostics import check_connection
from connector.workspace import Worktrees, WorkspaceError

HELP = """/status
/checkpoint AGENT PROGRESS
/done AGENT RESULTS
/link AGENT PULL_REQUEST_URL
/commit AGENT CHECKPOINT_MESSAGE
/block AGENT quota|budget|rate_limit|process_crash|provider_error|unknown
/recover AGENT
/send AGENT RECIPIENT|all MESSAGE
/ask AGENT RECIPIENT QUESTION
/approve REQUEST_ID
/deny REQUEST_ID
/quit"""


async def terminal(connector):
    session = PromptSession()
    print(HELP)
    while True:
        try:
            line = (await session.prompt_async("agentmesh> ")).strip()
        except (EOFError, KeyboardInterrupt):
            return
        parts = line.split(maxsplit=2)
        if not parts:
            continue
        command = parts[0]
        try:
            if command == "/quit":
                return
            if command == "/help":
                print(HELP)
            elif command in {"/approve", "/deny"} and len(parts) == 2:
                connector.decide_permission(parts[1], command == "/approve")
            elif command == "/status":
                for worker in connector.snapshot.get("agents", []):
                    print(f"{worker['name']} · {worker['status']} · {worker['id']}")
            elif command in {"/send", "/ask"} and len(parts) == 3:
                target, message = parts[2].split(maxsplit=1)
                sender = connector.identifier(parts[1])
                current = connector.assignments.get(sender)
                await connector.command("message", dict(
                    message_id=str(uuid4()), sender_id=sender,
                    recipient_id=None if target == "all" else connector.identifier(target, local=False),
                    task_id=current["id"] if current else None,
                    type="information.request" if command == "/ask" else "message", text=message,
                ))
            elif command in {"/checkpoint", "/done", "/block", "/link", "/commit"} and len(parts) == 3:
                await connector.manual(command, parts[1], parts[2])
            elif command == "/recover" and len(parts) == 2:
                await connector.manual(command, parts[1], "")
            else:
                print("Enter /help for commands.")
        except (ValueError, ConnectorError, WorkspaceError) as error:
            print(str(error))


async def run(connector, headless):
    connector.interactive_permissions = not headless
    if headless:
        await connector.run()
        return
    with patch_stdout():
        jobs = (asyncio.create_task(connector.run()), asyncio.create_task(terminal(connector)))
        try:
            done, _ = await asyncio.wait(jobs, return_when=asyncio.FIRST_COMPLETED)
            for job in done:
                job.result()
        finally:
            for job in jobs:
                job.cancel()
            await asyncio.gather(*jobs, return_exceptions=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--version", action="version", version="AgentMesh connector protocol 1; access verification supported")
    parser.add_argument("--init", type=Path, help="Create a starter config with unique device and agent IDs.")
    parser.add_argument("--config", type=Path, default=Path(".agentmesh/device.json"))
    parser.add_argument("--credentials", type=Path, help="Read a private participant credential file instead of prompting.")
    parser.add_argument("--check", action="store_true", help="Compare HTTP and WebSocket identity without registering workers or calling AI.")
    parser.add_argument("--server", default="http://127.0.0.1:8000")
    parser.add_argument("--project", type=UUID)
    parser.add_argument("--repository", type=Path)
    parser.add_argument("--workspace-root", type=Path, default=Path(".agentmesh/worktrees"))
    parser.add_argument("--fetch-origin", action="store_true", help="Fetch a missing checkpoint from the clone's authorized origin.")
    parser.add_argument("--headless", action="store_true")
    parser.add_argument("--heartbeat", default=10.0, type=float)
    options = parser.parse_args()
    if options.init:
        try:
            options.init.parent.mkdir(parents=True, exist_ok=True)
            with options.init.open("x", encoding="utf-8") as file:
                json.dump({
                    "device_id": str(uuid4()), "name": "Workstation", "agents": [{
                        "id": str(uuid4()), "name": "Builder", "provider": "Manual coding tool",
                        "capabilities": ["frontend"], "mode": "manual", "budget": 10,
                    }],
                }, file, indent=2)
        except OSError:
            parser.error("Could not create the config. Use a path that does not already exist.")
        print(f"Created {options.init}. Edit the agent and device settings before connecting.")
        return
    if options.project is None or not 0 < options.heartbeat <= 30:
        parser.error("--project and a positive heartbeat interval up to 30 seconds are required.")
    try:
        config = RegisterDevice.model_validate_json(options.config.read_text(encoding="utf-8-sig")).model_dump(mode="json")
        address = urlsplit(options.server)
        if address.scheme not in {"http", "https", "ws", "wss"} or not address.hostname or address.username or address.password or address.path not in {"", "/"} or address.query or address.fragment:
            raise ValueError
    except ValidationError as error:
        fields = ", ".join(f"{'.'.join(map(str, item['loc']))}: {item['type']}"
                           for item in error.errors(include_input=False)[:6])
        parser.error("Invalid device config. " + fields)
    except (ValueError, OSError):
        parser.error("Use a valid device config and a host URL such as http://127.0.0.1:8000.")
    automated = {agent["mode"] for agent in config["agents"] if agent["mode"] in MODE_TO_TOOL}
    executables = {mode: resolve_tool(MODE_TO_TOOL[mode]) for mode in automated}
    if not options.check and automated and (not options.repository or any(command is None for command in executables.values())):
        parser.error("Automated workers require a runnable local provider CLI and --repository. Run python -m connector.providers.")
    try:
        workspace = Worktrees(options.repository, options.workspace_root, str(options.project),
                              fetch_origin=options.fetch_origin) if options.repository else None
    except (OSError, WorkspaceError):
        parser.error("The local repository or workspace path is unavailable.")
    if options.credentials:
        try:
            credentials = json.loads(options.credentials.read_text(encoding="utf-8-sig"))
            if credentials["project_id"] != str(options.project) or not isinstance(credentials["key"], str):
                raise ValueError
            key = credentials["key"]
        except (ValueError, KeyError, TypeError, OSError):
            parser.error("Use a participant credential file for the project selected by --project.")
        print("Credential source: private participant access file.")
    else:
        key = os.getenv("AGENTMESH_PROJECT_KEY")
        if key:
            print("Credential source: AGENTMESH_PROJECT_KEY environment variable. This overrides the terminal prompt.")
        else:
            key = getpass("Project connector key (not deployment token or invitation): ")
    key = key.strip()
    if not re.fullmatch(r"[A-Za-z0-9_-]{16,160}", key):
        parser.error("The key contains invalid characters or length. Use the downloaded participant access file.")
    url = urlunsplit(("wss" if address.scheme in {"https", "wss"} else "ws", address.netloc,
                      f"/api/v1/projects/{options.project}/live", "", ""))
    if options.check:
        try:
            asyncio.run(check_connection(url, options.project, key))
        except (ConnectorError, OSError, TimeoutError, httpx.HTTPError, WebSocketException) as error:
            print(str(error).replace(key, "[redacted]")[:500])
            parser.exit(status=1)
        return
    connector = DeviceConnector(url, key, config, workspace, executables, heartbeat=options.heartbeat)
    try:
        asyncio.run(run(connector, options.headless))
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
