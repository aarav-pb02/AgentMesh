"""Exercise connector failures over real sockets without provider requests."""
import asyncio
import json
from pathlib import Path
from secrets import token_hex
from uuid import uuid4

from backend.api import mount_mvp
from backend.models import CreateProject, JoinProject
from backend.store import Store
from connector.session import DeviceConnector
from server.app import create_app
from server.credentials import rotate
from test_mesh import running_server


def config(*, host=False):
    return {"device_id": str(uuid4()), "name": "Manual fixture",
            "agents": [{"id": str(uuid4()), "name": "Manual worker", "provider": "Manual",
                        "mode": "manual", "capabilities": ["frontend"], "host_worker": host}]}


def test_rejected_key_stops_and_explains_authentication(tmp_path):
    async def scenario():
        token = token_hex(32)
        store = Store(tmp_path / "mesh.sqlite3")
        host = store.create(CreateProject(name="Auth", prompt="Test manual registration", deployment_key=token))
        app = create_app(token)
        mount_mvp(app, store, token)
        logs = []
        async with running_server(app) as url:
            # The deployment token is valid for creating projects, not connector login.
            worker = DeviceConnector(url.removesuffix("/ws") +
                f"/api/v1/projects/{host['project_id']}/live", token, config(), display=logs.append)
            await asyncio.wait_for(worker.run(), 5)
        assert any("Project authentication rejected" in line for line in logs)
        assert not any("Reconnecting" in line for line in logs)
        assert all(token not in line for line in logs)
    asyncio.run(scenario())


def test_member_cannot_register_host_worker_and_gets_actual_reason(tmp_path):
    async def scenario():
        token = token_hex(32)
        store = Store(tmp_path / "mesh.sqlite3")
        host = store.create(CreateProject(name="Registration", prompt="Test roles", deployment_key=token))
        member = store.join(host["project_id"], JoinProject(invite=host["invite"], participant="Member"))
        app = create_app(token)
        mount_mvp(app, store, token)
        logs = []
        async with running_server(app) as url:
            worker = DeviceConnector(url.removesuffix("/ws") +
                f"/api/v1/projects/{host['project_id']}/live", member["key"], config(host=True), display=logs.append)
            await asyncio.wait_for(worker.run(), 5)
        assert any("Only a host can register a host worker." in line for line in logs)
        assert all(member["key"] not in line for line in logs)
    asyncio.run(scenario())


def test_key_rotation_preserves_projects_and_participant_ids(tmp_path, monkeypatch):
    # ACL behavior is checked by the real Windows rotation. Use an isolated folder in this fixture.
    monkeypatch.setattr("server.credentials.private_directory",
                        lambda path: path.mkdir(mode=0o700))
    database = tmp_path / "mesh.sqlite3"
    env = tmp_path / ".env"
    token = token_hex(32)
    env.write_text("AGENTMESH_TOKEN=" + token + "\nAGENTMESH_PORT=8000\n", encoding="utf-8")
    store = Store(database)
    host = store.create(CreateProject(name="Preserve", prompt="Existing work", deployment_key=token))
    before = store.view(host["project_id"], store.authorize(host["project_id"], host["key"]))
    files = rotate(database, env, tmp_path / "private")
    renewed = json.loads(files[0].read_text(encoding="utf-8"))
    assert renewed["participant_id"] == host["participant_id"]
    after = store.view(host["project_id"], store.authorize(host["project_id"], renewed["key"]))
    assert before == after
    assert token not in env.read_text(encoding="utf-8")
    assert renewed["invite"] != host["invite"]
