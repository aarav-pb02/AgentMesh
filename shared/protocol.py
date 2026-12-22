"""Version 1 wire format and client request validation."""

from datetime import datetime, timezone
from enum import StrEnum
from typing import Annotated, Literal
from uuid import UUID, uuid4

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, StringConstraints

MAX_BYTES = 16_384
HEARTBEAT_SECONDS = 10
IDLE_SECONDS = 35
REGISTER_SECONDS = 8

Name = Annotated[str, StringConstraints(
    strip_whitespace=True, min_length=1, max_length=48,
    pattern=r"^[^\p{C}\p{Zl}\p{Zp}]+$",
)]
ChatText = Annotated[str, StringConstraints(
    min_length=1, max_length=2_000, pattern=r"^[^\p{C}]+$",
)]
Token = Annotated[str, StringConstraints(min_length=1, max_length=128)]


class Kind(StrEnum):
    REGISTER = "register"
    REGISTERED = "registered"
    CREATE = "room.create"
    JOIN = "room.join"
    LEAVE = "room.leave"
    LIST = "clients.list"
    CLIENTS = "clients"
    DIRECT = "message.direct"
    BROADCAST = "message.broadcast"
    HEARTBEAT = "heartbeat"
    HEARTBEAT_ACK = "heartbeat.ack"
    ACK = "ack"
    STATUS = "status"
    ERROR = "error"


class WireModel(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class Envelope(WireModel):
    version: Annotated[int, Field(ge=1, le=1)]
    message_id: UUID
    type: Kind
    sender_id: UUID | None
    recipient_id: UUID | None
    room_id: UUID | None
    timestamp: AwareDatetime
    payload: dict[str, object]


def frame(
    kind: Kind, payload: dict[str, object] | None = None, *,
    sender: UUID | None = None, recipient: UUID | None = None,
    room: UUID | None = None,
) -> Envelope:
    return Envelope(
        version=1, message_id=uuid4(), type=kind, sender_id=sender,
        recipient_id=recipient, room_id=room, timestamp=datetime.now(timezone.utc),
        payload=payload if payload is not None else {},
    )


class Request(Envelope):
    # The authenticated socket supplies the sender identity.
    sender_id: None
    recipient_id: None
    room_id: None


class Registration(WireModel):
    name: Name
    token: Token


class RoomName(WireModel):
    name: Name


class Invitation(WireModel):
    key: Token


class TextPayload(WireModel):
    text: ChatText


class RegisterRequest(Request):
    type: Literal[Kind.REGISTER]
    payload: Registration


class CreateRequest(Request):
    type: Literal[Kind.CREATE]
    payload: RoomName


class JoinRequest(Request):
    type: Literal[Kind.JOIN]
    room_id: UUID
    payload: Invitation


class LeaveRequest(Request):
    type: Literal[Kind.LEAVE]
    room_id: UUID
    payload: WireModel


class ListRequest(Request):
    type: Literal[Kind.LIST]
    payload: WireModel


class DirectRequest(Request):
    type: Literal[Kind.DIRECT]
    recipient_id: UUID
    payload: TextPayload


class BroadcastRequest(Request):
    type: Literal[Kind.BROADCAST]
    room_id: UUID
    payload: TextPayload


class HeartbeatRequest(Request):
    type: Literal[Kind.HEARTBEAT]
    payload: WireModel
