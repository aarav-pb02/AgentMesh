"""Keep a client connected and restore its room memberships after a drop."""

import asyncio
from collections.abc import Callable
from time import monotonic
from uuid import UUID

from pydantic import ValidationError
from websockets.asyncio.client import ClientConnection, connect
from websockets.exceptions import WebSocketException

from shared.protocol import HEARTBEAT_SECONDS, MAX_BYTES, Envelope, Kind, frame


class AuthenticationFailed(Exception):
    pass


class MeshClient:
    def __init__(self, url: str, name: str, token: str, display: Callable[[str], None]) -> None:
        self.url = url
        self.name = name
        self.token = token
        self.display = display
        self.socket: ClientConnection | None = None
        self.rooms: dict[UUID, str] = {}
        self.pending_joins: dict[str, str] = {}

    async def run(self) -> None:
        delay = 1.0
        while True:
            connected_at = monotonic()
            self.display(f"Connecting to {self.url}")
            try:
                async with connect(
                    self.url, proxy=None, max_size=MAX_BYTES, open_timeout=5, close_timeout=2,
                ) as socket:
                    await self._run_session(socket)
            except AuthenticationFailed:
                self.display("Registration failed. Check AGENTMESH_TOKEN.")
                return
            except (OSError, TimeoutError, ValueError, WebSocketException, ValidationError) as error:
                self.display(f"Connection ended ({type(error).__name__}).")
            finally:
                self.socket = None
                self.pending_joins.clear()
            if monotonic() - connected_at >= 15:
                delay = 1.0
            self.display(f"Reconnecting in {delay:g}s.")
            await asyncio.sleep(delay)
            delay = min(delay * 2, 30)

    async def _receive(self, socket: ClientConnection) -> Envelope:
        return Envelope.model_validate_json(await socket.recv())

    async def _run_session(self, socket: ClientConnection) -> None:
        await socket.send(frame(Kind.REGISTER, {
            "name": self.name, "token": self.token,
        }).model_dump_json())
        async with asyncio.timeout(8):
            reply = await self._receive(socket)
        if reply.type == Kind.ERROR:
            self._show(reply)
            if reply.payload.get("code") in {"authentication_failed", "invalid_message"}:
                raise AuthenticationFailed
            return
        if reply.type != Kind.REGISTERED:
            raise ValueError("Expected a registration response.")

        for room_id, key in list(self.rooms.items()):
            request = frame(Kind.JOIN, {"key": key}, room=room_id)
            self.pending_joins[str(request.message_id)] = key
            await socket.send(request.model_dump_json())
            async with asyncio.timeout(5):
                while True:
                    event = await self._receive(socket)
                    self._show(event)
                    if event.payload.get("request_id") == str(request.message_id):
                        if event.type == Kind.ERROR and event.payload.get("code") == "room_forbidden":
                            self.rooms.pop(room_id, None)
                        break
            await asyncio.sleep(0.22)

        self.socket = socket
        self.display(f"Connected as {self.name} ({reply.recipient_id}).")
        heartbeat = asyncio.create_task(self._heartbeat(socket))
        reader = asyncio.create_task(self._listen(socket))
        try:
            done, _ = await asyncio.wait((heartbeat, reader), return_when=asyncio.FIRST_COMPLETED)
            for task in done:
                task.result()
        finally:
            self.socket = None
            heartbeat.cancel()
            reader.cancel()
            await asyncio.gather(heartbeat, reader, return_exceptions=True)

    async def _heartbeat(self, socket: ClientConnection) -> None:
        while True:
            await socket.send(frame(Kind.HEARTBEAT).model_dump_json())
            await asyncio.sleep(HEARTBEAT_SECONDS)

    async def _listen(self, socket: ClientConnection) -> None:
        async for raw in socket:
            self._show(Envelope.model_validate_json(raw))

    async def send(self, request: Envelope) -> None:
        socket = self.socket
        if socket is None:
            self.display("Waiting for a connection. Send the command again once connected.")
            return
        request_id = str(request.message_id)
        if request.type == Kind.JOIN:
            self.pending_joins[request_id] = str(request.payload["key"])
        try:
            await socket.send(request.model_dump_json())
        except (OSError, WebSocketException):
            self.pending_joins.pop(request_id, None)
            self.display("The connection dropped while sending.")

    def _show(self, event: Envelope) -> None:
        data = event.payload
        key = self.pending_joins.pop(str(data.get("request_id")), None)
        if event.type == Kind.ERROR:
            self.display(f"Error [{data['code']}] {data['message']}")
        elif event.type == Kind.CLIENTS:
            clients = data["clients"]
            self.display("Visible clients\n" + "\n".join(
                f"  {client['name']}  {client['id']}" for client in clients
            ))
        elif event.type == Kind.STATUS:
            action = data["event"]
            if action == "client.disconnected":
                self.display(f"{data['name']} disconnected ({event.sender_id}).")
            else:
                verb = "joined" if action == "room.member_joined" else "left"
                self.display(f"{data['name']} {verb} {data['room_name']} ({event.room_id}).")
        elif event.type == Kind.DIRECT:
            self.display(f"[direct] {data['name']} ({event.sender_id})  {data['text']}")
        elif event.type == Kind.BROADCAST:
            self.display(f"[room {event.room_id}] {data['name']}  {data['text']}")
        elif event.type == Kind.ACK:
            self._show_ack(event, key)

    def _show_ack(self, event: Envelope, key: str | None) -> None:
        data = event.payload
        action = data["action"]
        room = event.room_id
        if action == Kind.CREATE:
            self.rooms[room] = str(data["key"])
            self.display(f"Created {data['name']}. Share this command privately:\n/join {room} {data['key']}")
        elif action == Kind.JOIN:
            if key is not None:
                self.rooms[room] = key
            self.display(f"Joined {data['name']} ({room}).")
        elif action == Kind.LEAVE:
            self.rooms.pop(room, None)
            self.display(f"Left {data['name']} ({room}).")
        elif action == Kind.DIRECT:
            self.display(f"Direct message queued ({data['event_id']}).")
        elif action == Kind.BROADCAST:
            self.display(f"Room message queued for {data['queued']} client(s) ({data['event_id']}).")
