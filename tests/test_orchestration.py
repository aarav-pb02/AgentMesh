"""Exercise persisted scheduling, authorization and failover without AI usage."""
from dataclasses import dataclass
from secrets import token_hex
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from backend import models as m
from backend.api import mount_mvp
from backend.store import MeshError, Store
from server.app import create_app


@dataclass
class Clock:
    now: float = 1_782_000_000

    def __call__(self):
        return self.now


@pytest.fixture
def mesh(tmp_path):
    clock = Clock()
    store = Store(tmp_path / "mesh.sqlite3", clock=clock)
    data = m.CreateProject(name="Workshop", prompt="Build a task board", deployment_key=token_hex(32))
    session = store.create(data)
    project = session["project_id"]
    seat = store.authorize(project, session["key"])
    return store, clock, session, project, seat


def register(store, project, seat, *profiles):
    device = uuid4()
    agents = [dict(id=uuid4(), name=name, provider="Local", mode="manual", capabilities=skills,
                   host_worker=host, budget=budget) for name, skills, host, budget in profiles]
    store.register(project, seat, m.RegisterDevice(device_id=device, name="Workstation", agents=agents))
    return str(device), [str(agent["id"]) for agent in agents]


def task(store, project, seat, skill="backend"):
    return next(item for item in store.view(project, seat)["tasks"] if item["capabilities"] == [skill])


def action(store, project, seat, value, **kwargs):
    return store.host_action(project, seat, m.HostAction(action=value, **kwargs))


def save(store, project, seat, current, **kwargs):
    return store.progress(project, seat, m.Progress(
        task_id=current["id"], agent_id=current["agent_id"], version=current["version"],
        completed="API contract drafted", **kwargs,
    ))


def test_quota_failover_preserves_checkpoint_and_rejects_stale_owner(mesh, tmp_path):
    store, _, _, project, host = mesh
    _, (first, second) = register(store, project, host,
        ("Atlas", ["backend"], False, None), ("Relay", ["backend"], True, None))
    action(store, project, host, "start")
    original = task(store, project, host)
    assert original["agent_id"] == first
    save(store, project, host, original, remaining="Add input validation", commit="a"*40)
    store.error(project, host, m.ErrorReport(agent_id=first, reason="quota",
                task_id=original["id"], version=original["version"]))
    replacement = task(store, project, host)
    assert replacement["agent_id"] == second and replacement["version"] == original["version"] + 1
    assert replacement["status"] == "recovering"
    assert replacement["checkpoint"]["remaining"] == "Add input validation"
    with pytest.raises(MeshError, match="stale"):
        save(store, project, host, original)
    reopened = Store(tmp_path / "mesh.sqlite3")
    assert task(reopened, project, host)["checkpoint"]["commit"] == "a"*40
    history = reopened.view(project, host)["events"]
    assert [event["type"] for event in history][-3:] == ["agent.quota_exhausted", "task.flagged", "task.reassigned"]
    reopened.engine.dispose()


def test_device_heartbeat_does_not_hide_individual_worker_loss(mesh):
    store, clock, _, project, host = mesh
    device, (first, companion) = register(store, project, host,
        ("Atlas", ["backend"], False, None), ("Nova", ["frontend"], False, None))
    action(store, project, host, "start")
    original = task(store, project, host)
    assert original["agent_id"] == first
    for _ in range(3):
        clock.now += 10
        store.pulse(project, host, device, m.Pulse(agent_ids=[companion]))
        store.tick()
    view = store.view(project, host)
    assert view["devices"][0]["status"] == "online"
    assert next(agent for agent in view["agents"] if agent["id"] == first)["status"] == "unresponsive"
    for _ in range(3):
        clock.now += 10
        store.pulse(project, host, device, m.Pulse(agent_ids=[companion]))
        store.tick()
    assert task(store, project, host)["status"] == "flagged"
    assert task(store, project, host, "frontend")["status"] == "in_progress"
    with pytest.raises(MeshError, match="stale"):
        save(store, project, host, original)


def test_dependencies_and_budget_gate_assignment(mesh):
    store, _, _, project, host = mesh
    _, (worker,) = register(store, project, host, ("Atlas", ["backend"], False, 1))
    first = task(store, project, host)
    dependent = store.add_task(project, host, m.TaskInput(title="Integrate", description="Integrate routes",
        acceptance="Pass the integration test", capabilities=["backend"], dependencies=[first["id"]]))
    action(store, project, host, "start")
    assert next(item for item in store.view(project, host)["tasks"] if item["id"] == dependent["id"])["status"] == "blocked"
    current = task(store, project, host)
    store.progress(project, host, m.Progress(agent_id=worker, task_id=current["id"], version=current["version"],
                    completed="Routes ready"), finish=True)
    with pytest.raises(MeshError, match="stale"):
        save(store, project, host, current)
    action(store, project, host, "approve", task_id=first["id"])
    view = store.view(project, host)
    downstream = next(item for item in view["tasks"] if item["id"] == dependent["id"])
    assert downstream["status"] == "pending"
    assert view["agents"][0]["status"] == "budget_exhausted"
    assert view["agents"][0]["requests"] == 1


def test_direct_offline_replay_deduplication_and_room_isolation(mesh):
    store, _, session, project, host = mesh
    second = store.join(project, m.JoinProject(invite=session["invite"], participant="Teammate"))
    seat = store.authorize(project, second["key"])
    _, (a,) = register(store, project, host, ("A", ["testing"], False, None))
    _, (b,) = register(store, project, seat, ("B", ["testing"], False, None))
    outsider_session = store.join(project, m.JoinProject(invite=session["invite"], participant="Other teammate"))
    outsider = store.authorize(project, outsider_session["key"])
    message = m.Message(message_id=uuid4(), sender_id=a, recipient_id=b, text="Private checkpoint")
    store.send_message(project, host, message)
    store.send_message(project, host, message)
    for participant in (host, seat):
        events = store.history(project, participant, after=0)
        assert [event["text"] for event in events].count("Private checkpoint") == 1
    assert all(event["text"] != "Private checkpoint" for event in store.history(project, outsider, after=0))
    with pytest.raises(MeshError, match="does not belong"):
        store.send_message(project, outsider, message)
    with pytest.raises(MeshError, match="access key"):
        store.authorize(str(uuid4()), second["key"])
    with pytest.raises(MeshError, match="host"):
        action(store, project, seat, "start")


def test_mock_demo_runs_real_failover_and_finishes(tmp_path):
    store = Store(tmp_path / "demo.sqlite3")
    session = store.create(m.CreateProject(name="Demo", prompt="Build a task manager",
                                          deployment_key=token_hex(32), demo=True))
    project = session["project_id"]
    seat = store.authorize(project, session["key"])
    action(store, project, seat, "start")
    assert sum(item["status"] == "in_progress" for item in store.view(project, seat)["tasks"]) == 4
    store.demo(project, seat, m.DemoAction(action="quota"))
    failed_over = task(store, project, seat)
    agents = {agent["id"]:agent for agent in store.view(project, seat)["agents"]}
    assert agents[failed_over["agent_id"]]["name"] == "Relay"
    assert failed_over["checkpoint"] and failed_over["status"] == "recovering"
    store.demo(project, seat, m.DemoAction(action="finish"))
    assert store.view(project, seat)["status"] == "completed"


def test_live_dashboard_updates_and_authentication(tmp_path):
    deployment = token_hex(32)
    app = create_app(deployment)
    store = Store(tmp_path / "api.sqlite3")
    mount_mvp(app, store, deployment)
    with TestClient(app) as client:
        payload = dict(name="Dashboard", prompt="Build a project board", deployment_key=deployment, demo=True)
        denied = client.post("/api/v1/projects", json={**payload, "deployment_key": token_hex(32)})
        assert denied.status_code == 403
        response = client.post("/api/v1/projects", json=payload)
        assert response.status_code == 201, response.text
        data = response.json()
        path = "/api/v1/projects/" + data["project_id"]
        auth = {"Authorization":"Bearer "+data["key"]}
        assert client.get(path).status_code == 403
        with client.websocket_connect(path + "/live") as dashboard:
            dashboard.send_json({"key":data["key"]})
            assert dashboard.receive_json()["data"]["status"] == "draft"
            assert client.post(path+"/actions", json={"action":"start"}, headers=auth).status_code == 200
            for _ in range(8):
                snapshot = dashboard.receive_json()
                if snapshot["type"] == "snapshot" and snapshot["data"]["status"] == "running":
                    break
            else:
                pytest.fail("Dashboard did not receive a running snapshot")
            assert len(snapshot["data"]["agents"]) == 5
            assert client.post(path+"/demo", json={"action":"quota"},headers=auth).status_code == 200
            for _ in range(8):
                snapshot = dashboard.receive_json()
                if snapshot["type"] == "snapshot" and any(task["status"] == "recovering" for task in snapshot["data"]["tasks"]):
                    break
            else:
                pytest.fail("Dashboard did not receive a recovery snapshot")
            assert "task.reassigned" in {event["type"] for event in snapshot["data"]["events"]}


def test_disconnected_worker_cannot_renew_expired_lease(mesh):
    store, clock, _, project, host = mesh
    device, (first,) = register(store, project, host, ("Atlas", ["backend"], False, None))
    action(store, project, host, "start")
    original = task(store, project, host)
    clock.now += 61
    store.pulse(project, host, device, m.Pulse(agent_ids=[first]))
    assert task(store, project, host)["status"] == "flagged"
    with pytest.raises(MeshError, match="stale"):
        save(store, project, host, original)


def test_plan_import_decisions_and_task_pause(mesh):
    store, _, _, project, host = mesh
    plan = m.Plan(tasks=[
        dict(key="api", title="API", description="Implement APIs", acceptance="Tests pass",
             capabilities=["backend"]),
        dict(key="testing", title="Tests", description="Test the APIs", acceptance="Results recorded",
             capabilities=["testing"], depends_on=["api"]),
    ])
    invalid = m.Plan(tasks=list(reversed(plan.tasks)))
    with pytest.raises(MeshError, match="dependencies"):
        store.import_plan(project, host, invalid)
    assert len(store.view(project, host)["tasks"]) == 4
    store.import_plan(project, host, plan)
    store.record_decision(project, host, m.Decision(text="Use versioned JSON requests."))
    assert store.view(project, host)["decisions"][0]["text"] == "Use versioned JSON requests."
    register(store, project, host, ("Atlas", ["backend"], False, None))
    action(store, project, host, "start")
    current = task(store, project, host)
    action(store, project, host, "pause_task", task_id=current["id"])
    with pytest.raises(MeshError, match="stale"):
        save(store, project, host, current)
    action(store, project, host, "resume_task", task_id=current["id"])
    assert task(store, project, host)["version"] == current["version"] + 1
    with pytest.raises(MeshError, match="unstarted"):
        store.import_plan(project, host, plan)


def test_connector_message_reaches_recipient_stream(tmp_path):
    deployment = token_hex(32)
    app = create_app(deployment)
    store = Store(tmp_path / "message.sqlite3")
    mount_mvp(app, store, deployment)
    session = store.create(m.CreateProject(name="Messaging", prompt="Test live routing",
                                          deployment_key=deployment))
    project = session["project_id"]
    recipient = store.join(project, m.JoinProject(invite=session["invite"], participant="Recipient"))
    recipient_seat = store.authorize(project, recipient["key"])
    _, (target,) = register(store, project, recipient_seat, ("Beta", ["backend"], False, None))
    sender, device = str(uuid4()), str(uuid4())
    path = f"/api/v1/projects/{project}/live"
    with TestClient(app) as client, client.websocket_connect(path) as a, client.websocket_connect(path) as b:
        a.send_json({"key":session["key"]})
        b.send_json({"key":recipient["key"]})
        assert b.receive_json()["type"] == "snapshot"
        a.send_json({"type":"register","request_id":"register","data":{
            "device_id":device,"name":"Source device","agents":[{"id":sender,"name":"Alpha",
                "provider":"Manual","mode":"manual","capabilities":["frontend"]}],
        }})
        for _ in range(4):
            response = a.receive_json()
            if response.get("request_id") == "register":
                assert response["type"] == "ack"
                break
        else:
            pytest.fail("Device registration was not acknowledged")
        a.send_json({"type":"message","request_id":"chat","data":{
            "message_id":str(uuid4()),"sender_id":sender,"recipient_id":target,
            "text":"Can you share the contract?","type":"dependency.request",
        }})
        for _ in range(6):
            response = b.receive_json()
            received = response["data"] if response["type"] == "replay" else response["data"]["events"]
            if any(event["text"] == "Can you share the contract?" for event in received):
                break
        else:
            pytest.fail("Recipient never saw the message on its live connection")
