# AgentMesh Phase 1

AgentMesh connects terminal clients through a central FastAPI WebSocket server. A signed-in client can create project rooms, invite other clients, and exchange direct and room messages. The server validates and routes requests, tracks live presence, and keeps room state in memory.

## Architecture

Each terminal maintains one WebSocket connection to `/ws`. The server authenticates its first registration using a deployment token, assigns a UUID to the connection, and uses that identity for all routing. Joining a room requires its UUID and invitation key. Discovery and direct messages are restricted to clients in a shared room. A broadcast goes to the other connected members of its addressed room.

The server keeps separate registries for connections and rooms. A bounded queue per connection isolates slow receivers. Clients send heartbeats every 10 seconds and retry interrupted connections with exponential backoff. A reconnect creates a new client ID, then the client rejoins known rooms if the same server still has those rooms.

```text
AgentMesh/
├── server/
│   ├── __main__.py       Server launcher and local bind settings
│   ├── app.py            FastAPI endpoints and WebSocket transport
│   ├── connections.py    Connection registry, send queues, and rate limiter
│   ├── rooms.py          Room registry and membership checks
│   └── router.py         Request dispatch and authorized delivery
├── client/
│   ├── __main__.py       Terminal input and commands
│   └── session.py        Client networking, heartbeats, and reconnection
├── shared/
│   ├── protocol.py      Wire envelope and Pydantic request schemas
│   └── settings.py      Token configuration
├── tests/
│   ├── test_mesh.py      Real WebSocket integration tests
│   └── mesh_worker.py    Scripted client process used by the tests
├── docs/
│   └── protocol.md
├── requirements.txt
├── pytest.ini
├── .env.example
├── .gitignore
└── README.md
```

## Install

Install Python 3.11 or later and open a terminal in the `AgentMesh` directory. On Windows, use PowerShell.

```powershell
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env
.\.venv\Scripts\python.exe -c "import secrets; print(secrets.token_hex(32))"
```

On Linux or macOS:

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
cp .env.example .env
.venv/bin/python -c "import secrets; print(secrets.token_hex(32))"
```

Paste the generated token after `AGENTMESH_TOKEN=` in `.env`. Use the same token for all clients of this server. Keep `.env` private. All examples below use `python` for the interpreter. Use the appropriate virtual environment path above or activate the environment in each terminal.

## Try it with three terminals

From the project directory, run one command in each terminal.

| Terminal | Command |
| --- | --- |
| 1 | `python -m server` |
| 2 | `python -m client --name Alice` |
| 3 | `python -m client --name Bob` |

1. As Alice, enter `/create Demo Project`. Copy the printed `/join ROOM_ID INVITATION_KEY` command into Bob’s terminal.
2. As Alice, enter `/list`. Copy Bob’s client ID and run `/dm BOB_CLIENT_ID Hello Bob`. Bob should receive the message.
3. As Bob, enter `/say ROOM_ID Hello room`, using the room ID from the invite. Alice should receive the message and Bob should see a queue acknowledgment.
4. As Bob, enter `/leave ROOM_ID` and try another `/say`. Bob should see a room authorization error and Alice should receive no message.
5. Enter `/quit` to close each client. Stop the server with Ctrl+C. The health check is at `http://127.0.0.1:8000/health` while the server runs.

## Connect four laptops on the same Wi-Fi

1. Put all four laptops on the same trusted Wi-Fi. Use a network where peers can reach each other. A guest network may isolate devices.
2. Install the project and dependencies on each laptop. Configure the same `AGENTMESH_TOKEN` on every laptop through a private channel.
3. Find the server laptop’s private Wi-Fi IPv4 address using Windows `ipconfig` or the Wi-Fi details in macOS or Linux network settings. If the address is `192.168.1.23`, run:

   ```sh
   python -m server --host 192.168.1.23 --port 8000
   ```

4. Open a client terminal on each laptop, including a second terminal on the server laptop. Substitute the real address and choose a distinct display name per client.

   ```sh
   python -m client --server ws://192.168.1.23:8000/ws --name Alice
   ```

5. On one laptop, create a room with `/create Demo Project`. Share its printed join command privately with the other three laptops. Run `/list` after everyone joins and check for four client IDs. Send a direct message to one laptop, then send a room message with `/say ROOM_ID Hello everyone` and check that the other three receive it.
6. If a client cannot connect, first try opening `http://192.168.1.23:8000/health` from that laptop. Check the Wi-Fi address, the selected port, and local network policy. AgentMesh makes no firewall changes. Keep the server on the trusted LAN and avoid router port forwarding.

Both programs accept configuration through `.env` or environment variables. `AGENTMESH_HOST` and `AGENTMESH_PORT` set the server bind address. `AGENTMESH_URL` sets the client URL. Command-line flags override those defaults. The server launcher accepts loopback and private IPv4 interface addresses.

## Run tests

```sh
python -m pytest -q
```

The suite starts Uvicorn on loopback and includes four independent client subprocesses. It covers registration, discovery, direct messages, broadcasts, room isolation, malformed and unauthorized requests, frame size limits, rate limiting, disconnection, heartbeat timeout, automatic room rejoin, and server shutdown.

## Known limitations

- Plain `ws://` traffic exposes tokens, invitations, and messages to anyone who can observe the network. Use a trusted LAN.
- Authentication uses one shared deployment token. Display names can repeat and client IDs change on reconnect. Anyone who holds a room invitation and the deployment token can join that room.
- Rooms and invitations reset when the server restarts. Empty rooms stay available for rejoin until restart, and there is no room deletion or invitation revocation in Phase 1.
- Chat is live only. Queue acknowledgments report that the server accepted messages for sending. There is no offline delivery, history, read receipt, or replay of commands interrupted by a disconnect.
- Run one server process. Its room and connection registries are local to that process. The default caps are 48 simultaneous sockets, 128 rooms, and 32 memberships per client.

See [the protocol reference](protocol.md) for message fields, event semantics, and error responses.
