"""Interactive AgentMesh terminal client."""

import argparse
import asyncio
import os
from urllib.parse import urlsplit
from uuid import UUID

from dotenv import load_dotenv
from prompt_toolkit import PromptSession
from prompt_toolkit.patch_stdout import patch_stdout

from client.session import MeshClient
from shared.protocol import Envelope, Kind, Registration, frame
from shared.settings import read_token

HELP = """Commands
  /create ROOM NAME
  /join ROOM_ID INVITATION_KEY
  /leave ROOM_ID
  /list
  /dm CLIENT_ID MESSAGE
  /say ROOM_ID MESSAGE
  /quit
  /help"""


def command_request(line: str) -> Envelope:
    command, _, arguments = line.partition(" ")
    arguments = arguments.strip()
    match command:
        case "/create" if arguments:
            return frame(Kind.CREATE, {"name": arguments})
        case "/join":
            room, key = arguments.split()
            return frame(Kind.JOIN, {"key": key}, room=UUID(room))
        case "/leave" if arguments:
            return frame(Kind.LEAVE, room=UUID(arguments))
        case "/list" if not arguments:
            return frame(Kind.LIST)
        case "/dm" | "/say":
            target, message = arguments.split(maxsplit=1)
            if command == "/dm":
                return frame(Kind.DIRECT, {"text": message}, recipient=UUID(target))
            return frame(Kind.BROADCAST, {"text": message}, room=UUID(target))
    raise ValueError("Unknown or incomplete command.")


async def prompt(client: MeshClient) -> None:
    terminal = PromptSession()
    print(HELP)
    while True:
        try:
            line = (await terminal.prompt_async("mesh> ")).strip()
        except (EOFError, KeyboardInterrupt):
            return
        if not line:
            continue
        if line == "/quit":
            return
        if line == "/help":
            print(HELP)
            continue
        try:
            request = command_request(line)
        except ValueError:
            print("Invalid command or ID. Enter /help for usage.")
        else:
            await client.send(request)


async def run(client: MeshClient) -> None:
    with patch_stdout():
        tasks = (asyncio.create_task(client.run()), asyncio.create_task(prompt(client)))
        try:
            finished, _ = await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
            for task in finished:
                task.result()
        finally:
            for task in tasks:
                task.cancel()
            await asyncio.gather(*tasks, return_exceptions=True)
            print("Disconnected.")


def main() -> None:
    load_dotenv()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--name", required=True)
    parser.add_argument("--server", default=os.getenv("AGENTMESH_URL", "ws://127.0.0.1:8000/ws"))
    options = parser.parse_args()
    try:
        registration = Registration(name=options.name, token=read_token())
    except ValueError:
        parser.error("Use a valid display name (1–48 characters) and set AGENTMESH_TOKEN to 24–128 ASCII letters or digits.")
    try:
        url = urlsplit(options.server)
        if (
            url.scheme not in ("ws", "wss") or not url.hostname
            or url.path != "/ws" or url.username or url.password or url.query or url.fragment
            or url.port == 0
        ):
            raise ValueError
    except ValueError:
        parser.error("Use a WebSocket address such as ws://127.0.0.1:8000/ws.")
    try:
        asyncio.run(run(MeshClient(options.server, registration.name, registration.token, print)))
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
