"""Authorize client requests and route server events."""

import logging
from secrets import compare_digest
from typing import Annotated

from pydantic import Field, TypeAdapter

from server.connections import Connection, Connections
from server.rooms import RequestError, Room, RoomRegistry
from shared.protocol import (
    BroadcastRequest, CreateRequest, DirectRequest, HeartbeatRequest, JoinRequest,
    Kind, LeaveRequest, ListRequest, RegisterRequest, Request, frame,
)

logger = logging.getLogger(__name__)
request_adapter = TypeAdapter(Annotated[
    RegisterRequest | CreateRequest | JoinRequest | LeaveRequest | ListRequest
    | DirectRequest | BroadcastRequest | HeartbeatRequest,
    Field(discriminator="type"),
])


class Router:
    def __init__(self, token: str) -> None:
        self.token = token.encode()
        self.connections = Connections()
        self.rooms = RoomRegistry()

    def disconnect(self, client: Connection) -> None:
        peers = self.rooms.peers(client.id)
        self.rooms.remove_client(client.id)
        self.connections.remove(client)
        if client.name is not None:
            event = frame(Kind.STATUS, {
                "event": "client.disconnected", "name": client.name,
            }, sender=client.id)
            for peer in peers:
                self.connections.deliver(peer, event)
            logger.info("Disconnected client %s", client.id)

    def room_status(self, room: Room, client: Connection, event: str) -> None:
        message = frame(Kind.STATUS, {
            "event": event, "name": client.name, "room_name": room.name,
        }, sender=client.id, room=room.id)
        for member in room.members - {client.id}:
            self.connections.deliver(member, message)

    def handle(self, client: Connection, request: Request) -> None:
        details: dict[str, object] = {"request_id": str(request.message_id)}
        response = Kind.ACK
        room_id = None

        if client.name is None:
            if not isinstance(request, RegisterRequest):
                raise RequestError("registration_required", "Register before sending requests.")
            if not compare_digest(self.token, request.payload.token.encode()):
                logger.info("Rejected registration for connection %s", client.id)
                raise RequestError("authentication_failed", "The registration token is invalid.")
            client.name = request.payload.name
            response = Kind.REGISTERED
            details["name"] = client.name
            logger.info("Registered client %s", client.id)
        elif isinstance(request, RegisterRequest):
            raise RequestError("already_registered", "This connection is already registered.")
        elif isinstance(request, HeartbeatRequest):
            response = Kind.HEARTBEAT_ACK
        elif isinstance(request, CreateRequest):
            room = self.rooms.create(request.payload.name, client.id)
            room_id = room.id
            details.update(action="room.create", name=room.name, key=room.key)
            logger.info("Client %s created room %s", client.id, room_id)
        elif isinstance(request, JoinRequest):
            room, joined = self.rooms.join(request.room_id, request.payload.key, client.id)
            room_id = room.id
            details.update(action="room.join", name=room.name)
            if joined:
                self.room_status(room, client, "room.member_joined")
        elif isinstance(request, LeaveRequest):
            room = self.rooms.require_member(request.room_id, client.id)
            room.members.remove(client.id)
            room_id = room.id
            details.update(action="room.leave", name=room.name)
            self.room_status(room, client, "room.member_left")
        elif isinstance(request, ListRequest):
            ids = self.rooms.peers(client.id) | {client.id}
            response = Kind.CLIENTS
            details["clients"] = [
                {"id": str(peer.id), "name": peer.name}
                for peer in self.connections.active.values() if peer.id in ids
            ]
        elif isinstance(request, DirectRequest):
            recipient = request.recipient_id
            if recipient not in self.rooms.peers(client.id):
                raise RequestError("recipient_unavailable", "The recipient must be online in a shared room.")
            event = frame(Kind.DIRECT, {
                "text": request.payload.text, "name": client.name,
            }, sender=client.id, recipient=recipient)
            if not self.connections.deliver(recipient, event):
                raise RequestError("recipient_unavailable", "The recipient connection is unavailable.")
            details.update(action=Kind.DIRECT, event_id=str(event.message_id))
        elif isinstance(request, BroadcastRequest):
            room = self.rooms.require_member(request.room_id, client.id)
            room_id = room.id
            event = frame(Kind.BROADCAST, {
                "text": request.payload.text, "name": client.name,
            }, sender=client.id, room=room.id)
            queued = sum(
                self.connections.deliver(member, event) for member in room.members - {client.id}
            )
            details.update(action=Kind.BROADCAST, event_id=str(event.message_id), queued=queued)

        client.enqueue(frame(response, details, recipient=client.id, room=room_id))
