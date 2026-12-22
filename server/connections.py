"""Connection state and bounded queues for WebSocket writers."""

import asyncio
from dataclasses import dataclass, field
from time import monotonic
from uuid import UUID, uuid4

from shared.protocol import Envelope

MAX_CONNECTIONS = 48
OUTBOX_SIZE = 64
RATE_PER_SECOND = 5
RATE_BURST = 20


@dataclass
class Connection:
    id: UUID = field(default_factory=uuid4)
    name: str | None = None
    outbox: asyncio.Queue[Envelope] = field(
        default_factory=lambda: asyncio.Queue(maxsize=OUTBOX_SIZE),
    )
    overloaded: asyncio.Event = field(default_factory=asyncio.Event)
    tokens: float = RATE_BURST
    refill_at: float = field(default_factory=monotonic)

    def allow_request(self) -> bool:
        now = monotonic()
        self.tokens = min(RATE_BURST, self.tokens + (now - self.refill_at) * RATE_PER_SECOND)
        self.refill_at = now
        if self.tokens < 1:
            return False
        self.tokens -= 1
        return True

    def enqueue(self, message: Envelope) -> bool:
        if self.overloaded.is_set():
            return False
        try:
            self.outbox.put_nowait(message)
        except asyncio.QueueFull:
            self.overloaded.set()
            return False
        return True


class Connections:
    def __init__(self) -> None:
        self.active: dict[UUID, Connection] = {}

    def open(self) -> Connection | None:
        if len(self.active) >= MAX_CONNECTIONS:
            return None
        connection = Connection()
        self.active[connection.id] = connection
        return connection

    def remove(self, connection: Connection) -> None:
        self.active.pop(connection.id, None)

    def deliver(self, recipient: UUID, message: Envelope) -> bool:
        connection = self.active.get(recipient)
        return (
            connection is not None and connection.name is not None
            and connection.enqueue(message)
        )
