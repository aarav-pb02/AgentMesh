"""FastAPI transport for the AgentMesh protocol."""

import asyncio
from time import monotonic

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from pydantic import ValidationError

from server.connections import Connection
from server.rooms import RequestError
from server.router import Router, request_adapter
from shared.protocol import IDLE_SECONDS, MAX_BYTES, REGISTER_SECONDS, Kind, frame


def send_error(client: Connection, code: str, message: str, request_id: str | None = None) -> None:
    client.enqueue(frame(Kind.ERROR, {
        "code": code, "message": message, "request_id": request_id,
    }, recipient=client.id if client.name is not None else None))


async def write_messages(socket: WebSocket, client: Connection) -> None:
    while True:
        message = await client.outbox.get()
        try:
            async with asyncio.timeout(3):
                await socket.send_text(message.model_dump_json())
        finally:
            client.outbox.task_done()


async def read_messages(socket: WebSocket, client: Connection, router: Router) -> int:
    deadline = monotonic() + REGISTER_SECONDS
    while True:
        try:
            remaining = deadline - monotonic()
            if remaining <= 0:
                raise TimeoutError
            async with asyncio.timeout(remaining):
                incoming = await socket.receive()
        except TimeoutError:
            send_error(client, "timeout", "Registration or heartbeat timed out.")
            return 1008
        if incoming["type"] == "websocket.disconnect":
            return 0
        if not client.allow_request():
            send_error(client, "rate_limit", "Too many requests. Reconnect and send more slowly.")
            return 1008
        raw = incoming.get("text")
        if raw is None:
            send_error(client, "invalid_message", "Send a JSON text message.")
            continue
        if len(raw.encode("utf-8")) > MAX_BYTES:
            send_error(client, "message_too_large", "The message exceeds 16 KiB.")
            return 1009
        try:
            request = request_adapter.validate_json(raw)
        except ValidationError:
            send_error(client, "invalid_message", "The envelope or payload does not match protocol v1.")
            continue

        try:
            router.handle(client, request)
        except RequestError as error:
            send_error(client, error.code, str(error), str(request.message_id))
            if error.code == "authentication_failed":
                return 1008
        else:
            if request.type in (Kind.REGISTER, Kind.HEARTBEAT):
                deadline = monotonic() + IDLE_SECONDS


def create_app(token: str) -> FastAPI:
    if not token:
        raise ValueError("A registration token is required.")
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
    router = Router(token)

    @app.get("/health")
    async def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.websocket("/ws")
    async def endpoint(socket: WebSocket) -> None:
        # AgentMesh is a terminal protocol. Reject browser-origin handshakes.
        if "origin" in socket.headers:
            await socket.close(code=1008)
            return

        await socket.accept()
        client = router.connections.open()
        if client is None:
            await socket.send_text(frame(Kind.ERROR, {
                "code": "server_full", "message": "The server has reached its connection limit.",
                "request_id": None,
            }).model_dump_json())
            await socket.close(code=1013)
            return

        reader = asyncio.create_task(read_messages(socket, client, router))
        writer = asyncio.create_task(write_messages(socket, client))
        overloaded = asyncio.create_task(client.overloaded.wait())
        tasks = (reader, writer, overloaded)
        try:
            done, _ = await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
            if writer in done:
                writer.result()
            close_code = reader.result() if reader in done else 1013
            if close_code:
                if reader in done and not client.overloaded.is_set():
                    async with asyncio.timeout(3):
                        await client.outbox.join()
                writer.cancel()
                await asyncio.gather(writer, return_exceptions=True)
                await socket.close(code=close_code)
        except (WebSocketDisconnect, OSError):
            pass
        except TimeoutError:
            writer.cancel()
            await asyncio.gather(writer, return_exceptions=True)
            try:
                await socket.close(code=1013)
            except (WebSocketDisconnect, OSError):
                pass
        finally:
            router.disconnect(client)
            for task in tasks:
                task.cancel()
            await asyncio.gather(*tasks, return_exceptions=True)

    return app
