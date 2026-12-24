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
from connector.diagnostics import check_connection
from backend.store import MeshError
import pytest
import httpx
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


def test_host_and_participant_authenticate_independently(tmp_path):
    async def scenario():
        token = token_hex(32)
        store = Store(tmp_path / "mesh.sqlite3")
        host = store.create(CreateProject(name="Separate credentials", prompt="Test identity", deployment_key=token))
        member = store.join(host["project_id"], JoinProject(invite=host["invite"], participant="PC"))
        app = create_app(token)
        mount_mvp(app, store, token)
        async with running_server(app) as url:
            address = url.removesuffix("/ws") + f"/api/v1/projects/{host['project_id']}/live"
            for session in (host, member):
                result = await check_connection(address, host["project_id"], session["key"], display=lambda _: None)
                assert result["participant_id"] == session["participant_id"]
            host_seat = store.authorize(host["project_id"], host["key"])
            assert store.view(host["project_id"], host_seat)["agents"] == []
            workers = [DeviceConnector(address, host["key"], config(host=True), display=lambda _: None),
                       DeviceConnector(address, member["key"], config(), display=lambda _: None)]
            jobs = [asyncio.create_task(worker.run()) for worker in workers]
            try:
                async with asyncio.timeout(6):
                    while not all(worker.ready for worker in workers):
                        await asyncio.sleep(.03)
                online = store.view(host["project_id"], host_seat)["agents"]
                assert {agent["owner"] for agent in online} == {host["participant_id"], member["participant_id"]}
            finally:
                for job in jobs:
                    job.cancel()
                await asyncio.gather(*jobs, return_exceptions=True)
    asyncio.run(scenario())


def test_authentication_reports_key_kind_project_and_revocation(tmp_path):
    async def scenario():
        token = token_hex(32)
        store = Store(tmp_path / "mesh.sqlite3")
        host = store.create(CreateProject(name="One", prompt="Test auth", deployment_key=token))
        other = store.create(CreateProject(name="Two", prompt="Test scope", deployment_key=token))
        app = create_app(token)
        mount_mvp(app, store, token)
        async with running_server(app) as url, httpx.AsyncClient(trust_env=False) as http:
            access = url.replace("ws://", "http://").removesuffix("/ws") + f"/api/v1/projects/{host['project_id']}/access"
            for value, expected in ((token, "deployment_token"), (host["invite"], "invitation_key"),
                                    (other["key"], "wrong_project"), ("bad key copied with space", "invalid_key_format")):
                result = await http.get(access, headers={"Authorization": "Bearer " + value})
                assert result.status_code == 403
                assert result.json()["code"] == expected
                assert value not in result.text
            headers = {"Authorization": "Bearer " + host["key"]}
            rotated = await http.post(access + "/rotate", headers=headers, json={})
            assert rotated.status_code == 200
            assert rotated.headers["cache-control"] == "no-store"
            assert rotated.json()["participant_id"] == host["participant_id"]
            assert (await http.get(access, headers=headers)).json()["code"] == "unknown_or_revoked_key"
            assert (await http.get(access, headers={"Authorization": "Bearer " + rotated.json()["key"]})).status_code == 200
    asyncio.run(scenario())


def test_member_cannot_regenerate_another_participant(tmp_path):
    token = token_hex(32)
    store = Store(tmp_path / "mesh.sqlite3")
    host = store.create(CreateProject(name="Permissions", prompt="Test access", deployment_key=token))
    member = store.join(host["project_id"], JoinProject(invite=host["invite"], participant="PC"))
    member_seat = store.authorize(host["project_id"], member["key"])
    with pytest.raises(MeshError, match="host"):
        store.regenerate_access(host["project_id"], member_seat, host["participant_id"])
    host_seat = store.authorize(host["project_id"], host["key"])
    store.revoke_access(host["project_id"], host_seat, member["participant_id"])
    with pytest.raises(MeshError) as error:
        store.authorize(host["project_id"], member["key"])
    assert error.value.code == "unknown_or_revoked_key"
