"""Launch AgentMesh on a trusted local interface."""

import argparse
import asyncio
import ipaddress
import logging
import os
from pathlib import Path
from uuid import UUID, uuid4

import uvicorn
from dotenv import load_dotenv

from backend.api import mount_mvp
from backend.store import Store
from server.app import create_app
from shared.protocol import MAX_BYTES
from shared.settings import read_token


def main() -> None:
    load_dotenv()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host", default=os.getenv("AGENTMESH_HOST", "127.0.0.1"))
    parser.add_argument("--port", type=int, default=os.getenv("AGENTMESH_PORT", "8000"))
    parser.add_argument("--database", default=os.getenv("AGENTMESH_DB", "agentmesh.sqlite3"))
    parser.add_argument("--suspect-after", type=float, default=os.getenv("AGENTMESH_SUSPECT_AFTER", "30"))
    parser.add_argument("--offline-after", type=float, default=os.getenv("AGENTMESH_OFFLINE_AFTER", "60"))
    parser.add_argument("--instance", type=UUID, default=uuid4())
    parser.add_argument("--stop-file", type=Path)
    parser.add_argument("--prepare", action="store_true", help="Check configuration and initialize SQLite.")
    options = parser.parse_args()
    try:
        token = read_token()
        address = ipaddress.IPv4Address(options.host)
        local_networks = [
            ipaddress.IPv4Network(network)
            for network in ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16")
        ]
        if not address.is_loopback and not any(address in network for network in local_networks):
            raise ValueError("Use a loopback or private LAN IPv4 address for --host.")
        if not 1 <= options.port <= 65535:
            raise ValueError("--port must be between 1 and 65535.")
        if not 0 < options.suspect_after < options.offline_after:
            raise ValueError("Require 0 < suspect-after < offline-after.")
    except ValueError as error:
        parser.error(str(error))

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
    store = Store(options.database, options.suspect_after, options.offline_after)
    if options.prepare:
        store.engine.dispose()
        print("AgentMesh configuration and SQLite are ready.")
        return
    app = create_app(token)
    mount_mvp(app, store, token)

    @app.get("/api/v1/instance")
    async def instance():
        return {"service": "agentmesh", "instance": str(options.instance), "pid": os.getpid()}

    config = uvicorn.Config(
        app, host=str(address), port=options.port, ws="websockets-sansio",
        ws_max_size=MAX_BYTES, ws_per_message_deflate=False,
        timeout_graceful_shutdown=5, proxy_headers=False,
    )
    server = uvicorn.Server(config)

    async def serve():
        if not options.stop_file:
            await server.serve()
            return

        async def watch():
            while not server.should_exit:
                if options.stop_file.is_file():
                    server.should_exit = True
                    return
                await asyncio.sleep(0.25)

        watcher = asyncio.create_task(watch())
        try:
            await server.serve()
        finally:
            watcher.cancel()
            await asyncio.gather(watcher, return_exceptions=True)

    asyncio.run(serve())


if __name__ == "__main__":
    main()
