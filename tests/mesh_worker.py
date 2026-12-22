"""Run the real client session in a separate process with scripted input."""

import asyncio
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from client.__main__ import command_request
from client.session import MeshClient


async def main():
    url, name = sys.argv[1:]
    client = MeshClient(url, name, os.environ["AGENTMESH_TOKEN"], print)
    service = asyncio.create_task(client.run())
    try:
        while line := await asyncio.to_thread(sys.stdin.readline):
            await client.send(command_request(line.strip()))
    finally:
        service.cancel()
        await asyncio.gather(service, return_exceptions=True)


if __name__ == "__main__":
    asyncio.run(main())
