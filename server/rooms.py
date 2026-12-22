"""In-memory rooms and invitation-based membership."""

from dataclasses import dataclass, field
from secrets import compare_digest, token_urlsafe
from uuid import UUID, uuid4

MAX_ROOMS = 128
MAX_MEMBERSHIPS = 32


class RequestError(Exception):
    def __init__(self, code: str, message: str) -> None:
        self.code = code
        super().__init__(message)


@dataclass
class Room:
    id: UUID
    name: str
    key: str
    members: set[UUID] = field(default_factory=set)


class RoomRegistry:
    def __init__(self) -> None:
        self.rooms: dict[UUID, Room] = {}

    def _check_membership_limit(self, client: UUID) -> None:
        if sum(client in room.members for room in self.rooms.values()) >= MAX_MEMBERSHIPS:
            raise RequestError("room_limit", "Leave a room before joining another one.")

    def create(self, name: str, client: UUID) -> Room:
        self._check_membership_limit(client)
        if len(self.rooms) >= MAX_ROOMS:
            raise RequestError("room_limit", "The server has reached its room limit.")
        room = Room(uuid4(), name, token_urlsafe(24), {client})
        self.rooms[room.id] = room
        return room

    def join(self, room_id: UUID, key: str, client: UUID) -> tuple[Room, bool]:
        room = self.rooms.get(room_id)
        if room is None or not compare_digest(room.key.encode(), key.encode()):
            raise RequestError("room_forbidden", "The room ID or invitation key is invalid.")
        if client in room.members:
            return room, False
        self._check_membership_limit(client)
        room.members.add(client)
        return room, True

    def require_member(self, room_id: UUID, client: UUID) -> Room:
        room = self.rooms.get(room_id)
        if room is None or client not in room.members:
            raise RequestError("room_forbidden", "Join this room first.")
        return room

    def peers(self, client: UUID) -> set[UUID]:
        peers: set[UUID] = set()
        for room in self.rooms.values():
            if client in room.members:
                peers.update(room.members)
        peers.discard(client)
        return peers

    def remove_client(self, client: UUID) -> None:
        for room in self.rooms.values():
            room.members.discard(client)
