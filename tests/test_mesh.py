"""Exercise the protocol over real loopback WebSockets."""

import asyncio
import os
import socket
import sys
from contextlib import AsyncExitStack, asynccontextmanager
from secrets import token_hex
from urllib.request import urlopen
from uuid import uuid4

import pytest
import uvicorn
from websockets.asyncio.client import connect
from websockets.exceptions import ConnectionClosed

from client.session import MeshClient
from server import app as server_app
from shared.protocol import MAX_BYTES, Envelope, Kind, frame

TOKEN = token_hex(32)


@asynccontextmanager
async def running_server(app=None):
    if app is None:
        app = server_app.create_app(TOKEN)
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        port = listener.getsockname()[1]
        server = uvicorn.Server(uvicorn.Config(
            app, ws="websockets-sansio", ws_max_size=MAX_BYTES, ws_per_message_deflate=False,
            log_level="error", timeout_graceful_shutdown=2,
        ))
        task = asyncio.create_task(server.serve(sockets=[listener]))
        try:
            async with asyncio.timeout(5):
                while not server.started:
                    if task.done():
                        task.result()
                        pytest.fail("Server exited during startup.")
                    await asyncio.sleep(0.01)
            yield f"ws://127.0.0.1:{port}/ws"
        finally:
            server.should_exit = True
            await asyncio.wait_for(task, 5)


async def receive(peer):
    return Envelope.model_validate_json(await asyncio.wait_for(peer.recv(), 4))


async def request(peer, kind, payload=None, *, expect=Kind.ACK, **addresses):
    outgoing = frame(kind, payload, **addresses)
    await peer.send(outgoing.model_dump_json())
    async with asyncio.timeout(4):
        while True:
            reply = await receive(peer)
            if reply.payload.get("request_id") == str(outgoing.message_id):
                assert reply.type == expect, reply
                return reply


async def register(peer, name, token=TOKEN, *, expect=Kind.REGISTERED):
    return await request(peer, Kind.REGISTER, {"name": name, "token": token}, expect=expect)


async def create_room(peer, name="Project"):
    reply = await request(peer, Kind.CREATE, {"name": name})
    return reply.room_id, reply.payload["key"]


async def join(peer, room, key):
    return await request(peer, Kind.JOIN, {"key": key}, room=room)


async def event(peer, kind):
    async with asyncio.timeout(4):
        while True:
            reply = await receive(peer)
            if reply.type == kind:
                return reply


async def empty(peer):
    with pytest.raises(TimeoutError):
        await asyncio.wait_for(peer.recv(), 0.1)


def test_four_independent_client_processes():
    async def scenario():
        async with running_server() as url, AsyncExitStack() as stack:
            async def start(name):
                environment = {**os.environ, "AGENTMESH_TOKEN": TOKEN}
                proc = await asyncio.create_subprocess_exec(
                    sys.executable, "-u", "tests/mesh_worker.py", url, name, env=environment,
                    stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE,
                )

                async def cleanup():
                    if proc.returncode is None:
                        proc.stdin.close()
                        try:
                            await asyncio.wait_for(proc.wait(), 6)
                        except TimeoutError:
                            proc.kill()
                            await proc.wait()
                            pytest.fail("Client process did not exit when its input closed.")
                    assert proc.returncode == 0

                stack.push_async_callback(cleanup)
                await read_line(proc, f"Connected as {name}")
                return proc

            async def read_line(proc, expected):
                async with asyncio.timeout(6):
                    while True:
                        line = await proc.stdout.readline()
                        assert line, f"Process exited before printing {expected!r}"
                        line = line.decode("utf-8").strip()
                        if expected in line:
                            return line

            async def command(proc, text):
                proc.stdin.write(f"{text}\n".encode())
                await proc.stdin.drain()

            alice, bob, carol, dev = await asyncio.gather(
                *(start(name) for name in ("Alice", "Bob", "Carol", "Dev"))
            )
            await command(alice, "/create Demo")
            invite = await read_line(alice, "/join ")
            _, room_id, _ = invite.split()
            for peer in (bob, carol, dev):
                await command(peer, invite)
            await asyncio.gather(*(read_line(peer, "Joined Demo") for peer in (bob, carol, dev)))
            await command(alice, "/list")
            dev_id = (await read_line(alice, "Dev  ")).split()[-1]
            await command(alice, f"/dm {dev_id} hello Dev")
            assert "[direct] Alice" in await read_line(dev, "hello Dev")
            await command(bob, f"/say {room_id} hello everyone")
            for line in await asyncio.gather(
                *(read_line(peer, "hello everyone") for peer in (alice, carol, dev))
            ):
                assert f"[room {room_id}] Bob" in line
            await read_line(bob, "Room message queued for 3 client(s)")

    asyncio.run(scenario())


def test_simultaneous_registration_and_health():
    async def scenario():
        async with running_server() as url, AsyncExitStack() as stack:
            peers = [await stack.enter_async_context(connect(url)) for _ in range(4)]
            replies = await asyncio.gather(*(register(peer, "Same name") for peer in peers))
            assert len({reply.recipient_id for reply in replies}) == 4

            def status():
                with urlopen(url.replace("ws://", "http://").replace("/ws", "/health"), timeout=3) as response:
                    return response.status, response.read()

            assert await asyncio.to_thread(status) == (200, b'{"status":"ok"}')

    asyncio.run(scenario())


def test_direct_message_and_server_identity():
    async def scenario():
        async with running_server() as url, connect(url) as alice, connect(url) as bob:
            a, b = await asyncio.gather(register(alice, "Alice"), register(bob, "Bob"))
            room, key = await create_room(alice)
            await join(bob, room, key)
            joined = await event(alice, Kind.STATUS)
            assert joined.sender_id == b.recipient_id
            assert joined.payload["event"] == "room.member_joined"
            ack = await request(alice, Kind.DIRECT, {"text": "private"}, recipient=b.recipient_id)
            received = await event(bob, Kind.DIRECT)
            assert received.sender_id == a.recipient_id
            assert received.recipient_id == b.recipient_id
            assert received.room_id is None
            assert received.payload == {"text": "private", "name": "Alice"}
            assert str(received.message_id) == ack.payload["event_id"]
            assert received.timestamp.tzinfo is not None

    asyncio.run(scenario())


def test_broadcast_isolation_discovery_and_leave():
    async def scenario():
        async with running_server() as url, AsyncExitStack() as stack:
            alice, bob, eve = [await stack.enter_async_context(connect(url)) for _ in range(3)]
            a, b, e = await asyncio.gather(
                register(alice, "Alice"), register(bob, "Bob"), register(eve, "Eve"),
            )
            room, key = await create_room(alice)
            await create_room(eve)
            await join(bob, room, key)
            await event(alice, Kind.STATUS)
            listing = await request(alice, Kind.LIST, expect=Kind.CLIENTS)
            assert {item["id"] for item in listing.payload["clients"]} == {
                str(a.recipient_id), str(b.recipient_id),
            }
            forbidden = await request(eve, Kind.JOIN, {"key": "wrong"}, room=room, expect=Kind.ERROR)
            assert forbidden.payload["code"] == "room_forbidden"
            forbidden = await request(eve, Kind.BROADCAST, {"text": "cross-room"}, room=room, expect=Kind.ERROR)
            assert forbidden.payload["code"] == "room_forbidden"
            forbidden = await request(alice, Kind.DIRECT, {"text": "cross-room"},
                                      recipient=e.recipient_id, expect=Kind.ERROR)
            assert forbidden.payload["code"] == "recipient_unavailable"
            ack = await request(alice, Kind.BROADCAST, {"text": "project update"}, room=room)
            assert ack.payload["queued"] == 1
            assert (await event(bob, Kind.BROADCAST)).room_id == room
            await empty(eve)
            await request(bob, Kind.LEAVE, room=room)
            assert (await event(alice, Kind.STATUS)).payload["event"] == "room.member_left"
            ack = await request(alice, Kind.BROADCAST, {"text": "after leave"}, room=room)
            assert ack.payload["queued"] == 0
            await empty(bob)

    asyncio.run(scenario())


def test_invalid_messages_and_spoofing():
    async def scenario():
        async with running_server() as url, connect(url) as peer:
            await register(peer, "Alice")
            invalid = [
                "{",
                b"binary",
                frame(Kind.LIST, sender=uuid4()).model_dump_json(),
                frame(Kind.LIST, {"unexpected": True}).model_dump_json(),
                frame(Kind.LIST).model_dump_json().replace('"version":1', '"version":2'),
                frame(Kind.LIST).model_dump_json().replace('"version":1', '"version":true'),
                frame(Kind.ERROR).model_dump_json(),
                frame(Kind.CREATE, {"name": "\x1b[2J"}).model_dump_json(),
            ]
            for raw in invalid:
                await peer.send(raw)
                assert (await receive(peer)).payload["code"] == "invalid_message"
            await request(peer, Kind.HEARTBEAT, expect=Kind.HEARTBEAT_ACK)
            await peer.send("x" * (MAX_BYTES + 1))
            with pytest.raises(ConnectionClosed) as closed:
                await receive(peer)
            assert closed.value.rcvd.code == 1009

    asyncio.run(scenario())


def test_authentication_required():
    async def scenario():
        async with running_server() as url, connect(url) as peer:
            error = await request(peer, Kind.LIST, expect=Kind.ERROR)
            assert error.payload["code"] == "registration_required"
            error = await register(peer, "Rejected", "incorrect", expect=Kind.ERROR)
            assert error.payload["code"] == "authentication_failed"
            with pytest.raises(ConnectionClosed) as closed:
                await receive(peer)
            assert closed.value.rcvd.code == 1008

    asyncio.run(scenario())


def test_disconnect_and_reconnect_restore_room():
    async def scenario():
        async with running_server() as url, connect(url) as host:
            owner = await register(host, "Host")
            room, key = await create_room(host)
            output = asyncio.Queue()
            client = MeshClient(url, "Reconnect", TOKEN, output.put_nowait)
            service = asyncio.create_task(client.run())
            try:
                async def printed(prefix):
                    async with asyncio.timeout(6):
                        while not (await output.get()).startswith(prefix):
                            pass

                await printed("Connected as")
                await client.send(frame(Kind.JOIN, {"key": key}, room=room))
                first = await event(host, Kind.STATUS)
                await printed("Joined")
                socket_connection = client.socket
                assert socket_connection is not None
                socket_connection.transport.abort()
                status = await event(host, Kind.STATUS)
                assert status.sender_id == first.sender_id
                assert status.payload["event"] == "client.disconnected"
                await printed("Reconnecting in 1s")
                await printed("Connected as")
                second = await event(host, Kind.STATUS)
                assert second.sender_id != first.sender_id
                await client.send(frame(Kind.DIRECT, {"text": "back online"}, recipient=owner.recipient_id))
                assert (await event(host, Kind.DIRECT)).payload["text"] == "back online"
            finally:
                service.cancel()
                await asyncio.gather(service, return_exceptions=True)

    asyncio.run(scenario())


def test_heartbeat_timeout(monkeypatch):
    monkeypatch.setattr(server_app, "IDLE_SECONDS", 0.25)

    async def scenario():
        async with running_server() as url, connect(url) as peer:
            await register(peer, "Idle")
            assert (await receive(peer)).payload["code"] == "timeout"
            with pytest.raises(ConnectionClosed) as closed:
                await receive(peer)
            assert closed.value.rcvd.code == 1008

    asyncio.run(scenario())


def test_server_shutdown_closes_active_socket():
    async def scenario():
        async with AsyncExitStack() as stack:
            async with running_server() as url:
                client = await stack.enter_async_context(connect(url))
                await register(client, "Shutdown")
            with pytest.raises(ConnectionClosed) as closed:
                await receive(client)
            assert closed.value.rcvd.code == 1012

    asyncio.run(scenario())


def test_rate_limit(monkeypatch):
    from server import connections

    monkeypatch.setattr(connections, "RATE_PER_SECOND", 0)

    async def scenario():
        async with running_server() as url, connect(url) as peer:
            await register(peer, "Fast")
            for _ in range(connections.RATE_BURST - 1):
                await request(peer, Kind.HEARTBEAT, expect=Kind.HEARTBEAT_ACK)
            await peer.send(frame(Kind.HEARTBEAT).model_dump_json())
            error = await receive(peer)
            assert error.payload["code"] == "rate_limit"

    asyncio.run(scenario())
