"""Transactional SQLite project state and durable event history."""
from contextlib import contextmanager
from hashlib import sha256
from secrets import compare_digest, token_urlsafe
import re
from time import time
from uuid import uuid4

from sqlalchemy import JSON, Column, Float, Integer, MetaData, String, Table, UniqueConstraint
from sqlalchemy import create_engine, insert, select, update
from sqlalchemy.engine import URL

from backend import scheduler as flow

metadata = MetaData()
projects = Table("projects", metadata, Column("id", String, primary_key=True),
                 Column("invite_hash", String, nullable=False), Column("state", JSON, nullable=False))
seats = Table("seats", metadata, Column("key_hash", String, primary_key=True),
              Column("project", String, nullable=False), Column("id", String, nullable=False),
              Column("name", String, nullable=False), Column("role", String, nullable=False))
events = Table("events", metadata, Column("seq", Integer, primary_key=True),
               Column("project", String, nullable=False, index=True),
               Column("id", String, nullable=False), Column("created", Float, nullable=False),
               Column("audience", JSON, nullable=True), Column("data", JSON, nullable=False),
               UniqueConstraint("project", "id"))


class MeshError(Exception):
    def __init__(self, message, status=409, code="request_rejected"):
        super().__init__(message)
        self.status = status
        self.code = code


def digest(value):
    return sha256(value.encode()).hexdigest()


class Store:
    def __init__(self, database, suspect_after=30, offline_after=60, clock=time):
        if not 0 < suspect_after < offline_after:
            raise ValueError("Heartbeat thresholds require 0 < suspect < offline.")
        self.engine = create_engine(URL.create("sqlite", database=str(database)))
        metadata.create_all(self.engine)
        self.suspect_after = suspect_after
        self.offline_after = offline_after
        self.clock = clock

    def create(self, data):
        project, invite, now = str(uuid4()), token_urlsafe(24), self.clock()
        state = dict(id=project, name=data.name, prompt=data.prompt, repository=data.repository,
                     demo=data.demo, mode=data.mode, team_size=data.team_size, status="draft",
                     tasks={}, agents={}, devices={}, decisions=[], demo_disconnected=[])
        for title, role, description in flow.PLAN:
            flow.add_task(state, dict(title=title, description=description,
                                     acceptance="Run the relevant checks and record results for review.",
                                     capabilities=[role], dependencies=[], priority=2), now)
        with self.engine.begin() as conn:
            conn.execute(insert(projects).values(id=project, invite_hash=digest(invite), state=state))
            session = self._seat(conn, project, data.participant, "host")
            if data.demo:
                self._seed_demo(state, session["participant_id"], now)
                conn.execute(update(projects).where(projects.c.id == project).values(state=state))
            self._emit(conn, project, now)("project.created", data.name)
        return {**session, "invite": invite}

    def _seat(self, conn, project, name, role):
        key, identifier = token_urlsafe(32), str(uuid4())
        conn.execute(insert(seats).values(key_hash=digest(key), project=project, id=identifier, name=name, role=role))
        return dict(key=key, project_id=project, participant_id=identifier, name=name, role=role)

    def join(self, project, data):
        with self.engine.begin() as conn:
            row = conn.execute(select(projects.c.invite_hash).where(projects.c.id == project)).first()
            if row is None or not compare_digest(row[0], digest(data.invite)):
                raise MeshError("Project or invitation is invalid.", 403)
            count = conn.execute(select(seats.c.id).where(seats.c.project == project)).all()
            if len(count) >= 40:
                raise MeshError("Project has reached its participant limit.", 429)
            return self._seat(conn, project, data.participant, "member")

    def authorize(self, project, key):
        if not isinstance(key, str) or not re.fullmatch(r"[A-Za-z0-9_-]{16,160}", key):
            raise MeshError("The connector key has invalid characters or length. Download a validated access file; copy only the key value when entering it manually.",
                            403, "invalid_key_format")
        with self.engine.connect() as conn:
            row = conn.execute(select(seats).where(seats.c.key_hash == digest(key))).mappings().first()
            if row and row["project"] != project:
                raise MeshError("This project access key belongs to a different project. Use the project ID in its access file.",
                                403, "wrong_project")
            if not row:
                invitation = conn.execute(select(projects.c.id).where(
                    projects.c.id == project, projects.c.invite_hash == digest(key))).first()
                if invitation:
                    raise MeshError("This is a project invitation. Join the project, then download your participant access file.",
                                    403, "invitation_key")
                raise MeshError("A valid project access key is required. This key is unknown or revoked on this server. Reopen your current participant session or obtain a renewed access file.",
                                403, "unknown_or_revoked_key")
        return {"id": row["id"], "name": row["name"], "role": row["role"]}

    def regenerate_access(self, project, seat, participant=None):
        target = participant or seat["id"]
        if target != seat["id"]:
            self._host(seat)
        key = token_urlsafe(32)
        with self.engine.begin() as conn:
            row = conn.execute(select(seats).where(seats.c.project == project, seats.c.id == target)).mappings().first()
            if row is None:
                raise MeshError("Participant was not found in this project.", 404)
            conn.execute(update(seats).where(seats.c.project == project, seats.c.id == target).values(key_hash=digest(key)))
            self._emit(conn, project, self.clock())("participant.key_regenerated", "Participant access was regenerated",
                                                   audience=[seat["id"], target])
        return dict(key=key, project_id=project, participant_id=target, name=row["name"], role=row["role"])

    def revoke_access(self, project, seat, participant):
        self._host(seat)
        if participant == seat["id"]:
            raise MeshError("Use regenerate access for your own host key to retain access.")
        with self.engine.begin() as conn:
            result = conn.execute(update(seats).where(seats.c.project == project, seats.c.id == participant).values(
                key_hash=digest(token_urlsafe(32))))
            if not result.rowcount:
                raise MeshError("Participant was not found in this project.", 404)
            self._emit(conn, project, self.clock())("participant.key_revoked", "Participant access was revoked",
                                                   audience=[seat["id"], participant])

    def invite(self, project, seat):
        self._host(seat)
        invite = token_urlsafe(24)
        with self.engine.begin() as conn:
            conn.execute(update(projects).where(projects.c.id == project).values(invite_hash=digest(invite)))
        return invite

    def history(self, project, seat, after=None, limit=180):
        with self.engine.connect() as conn:
            query = select(events).where(events.c.project == project)
            if after is not None:
                query = query.where(events.c.seq > after).order_by(events.c.seq.asc())
            else:
                query = query.order_by(events.c.seq.desc())
            rows = conn.execute(query).mappings()
            result = []
            for row in rows:
                if row["audience"] is None or seat["id"] in row["audience"]:
                    result.append({"seq": row["seq"], "id": row["id"], "at": row["created"], **row["data"]})
                    if len(result) >= limit:
                        break
        return result if after is not None else list(reversed(result))

    def view(self, project, seat):
        with self.engine.connect() as conn:
            state = conn.execute(select(projects.c.state).where(projects.c.id == project)).scalar_one()
        return {**state, "tasks": list(state["tasks"].values()), "agents": list(state["agents"].values()),
                "devices": list(state["devices"].values()), "events": self.history(project, seat),
                "participant": seat, "heartbeat": {"suspect": self.suspect_after, "offline": self.offline_after}}

    @contextmanager
    def transaction(self, project):
        now = self.clock()
        with self.engine.begin() as conn:
            state = conn.execute(select(projects.c.state).where(projects.c.id == project)).scalar_one_or_none()
            if state is None:
                raise MeshError("Project does not exist.", 404)
            yield state, now, self._emit(conn, project, now)
            flow.update_project_status(state, self._emit(conn, project, now))
            conn.execute(update(projects).where(projects.c.id == project).values(state=state))

    def _emit(self, conn, project, now):
        def emit(kind, text, *, message_id=None, audience=None, **metadata):
            identifier = message_id or str(uuid4())
            if message_id is not None:
                existing = conn.execute(select(events.c.id).where(events.c.project == project, events.c.id == identifier)).first()
                if existing:
                    return
            conn.execute(insert(events).values(
                project=project, id=identifier, created=now, audience=audience,
                data=dict(type=kind, text=text, project_id=project, **metadata),
            ))
        return emit

    @staticmethod
    def _host(seat):
        if seat["role"] != "host":
            raise MeshError("This operation requires the project host.", 403)

    @staticmethod
    def _agent(state, seat, identifier, device_id=None):
        agent = state["agents"].get(str(identifier))
        if agent is None or agent["owner"] != seat["id"] or (device_id and agent["device_id"] != device_id):
            raise MeshError("This agent does not belong to your participant session.", 403)
        return agent

    @staticmethod
    def _task(state, identifier):
        task = state["tasks"].get(str(identifier))
        if not task:
            raise MeshError("Task was not found.", 404)
        return task

    def add_task(self, project, seat, data):
        self._host(seat)
        with self.transaction(project) as (state, now, emit):
            payload = data.model_dump(mode="json")
            if len(state["tasks"]) >= 80 or not set(payload["dependencies"]) <= state["tasks"].keys():
                raise MeshError("Use existing dependencies and at most 80 tasks.")
            task = flow.add_task(state, payload, now)
            emit("task.created", task["title"], task_id=task["id"])
        return task

    def import_plan(self, project, seat, plan):
        self._host(seat)
        with self.transaction(project) as (state, now, emit):
            if state["status"] != "draft" or any(task["version"] for task in state["tasks"].values()):
                raise MeshError("A plan can replace only an unstarted draft.")
            mapped = {}
            state["tasks"] = {}
            for item in plan.tasks:
                if item.key in mapped or not set(item.depends_on) <= mapped.keys():
                    raise MeshError("Plan keys must be unique. List dependencies before their downstream tasks.")
                payload = item.model_dump(mode="json", exclude={"key", "depends_on"})
                task = flow.add_task(state, {**payload, "dependencies": [mapped[key] for key in item.depends_on]}, now)
                mapped[item.key] = task["id"]
            emit("plan.imported", f"Imported {len(mapped)} draft tasks")

    def record_decision(self, project, seat, data):
        self._host(seat)
        with self.transaction(project) as (state, now, emit):
            if len(state["decisions"]) >= 60:
                raise MeshError("This project has reached its decision limit.", 429)
            state["decisions"].append({"text": data.text, "at": now})
            emit("project.decision", data.text)

    def host_action(self, project, seat, data):
        self._host(seat)
        with self.transaction(project) as (state, now, emit):
            if state["status"] == "cancelled":
                raise MeshError("This project is closed.")
            if data.action in {"start", "resume", "pause"}:
                state["status"] = "paused" if data.action == "pause" else "running"
                if data.action == "start":
                    for task in state["tasks"].values():
                        task["reviewed"] = True
                emit("project." + state["status"], state["name"])
            elif data.action == "cancel_project":
                state["status"] = "cancelled"
                for task in state["tasks"].values():
                    if task["status"] not in flow.TERMINAL:
                        flow.release_agent(state, task)
                        task.update(status="cancelled", lease_until=None, reason="Project cancelled by host")
                emit("project.cancelled", state["name"])
            else:
                task = self._task(state, data.task_id)
                if data.action == "approve":
                    if task["status"] == "review":
                        task["status"] = "completed"
                        emit("task.completed", task["title"], task_id=task["id"])
                    elif task["status"] in {"pending", "blocked"}:
                        task["reviewed"] = True
                        emit("task.approved", task["title"], task_id=task["id"])
                    else:
                        raise MeshError("This task cannot be approved in its current state.")
                elif data.action == "cancel":
                    if task["status"] in flow.TERMINAL:
                        raise MeshError("This task is already closed.")
                    flow.release_agent(state, task)
                    task.update(status="cancelled", lease_until=None, reason="Cancelled by host")
                    emit("task.cancelled", task["title"], task_id=task["id"])
                elif data.action == "retry":
                    if task["status"] not in {"flagged", "failed"}:
                        raise MeshError("Only flagged or failed tasks can be retried.")
                    task.update(status="flagged", tried=[], attempts=0, reviewed=True)
                    emit("task.retry", task["title"], task_id=task["id"])
                elif data.action == "pause_task":
                    if task["status"] in flow.TERMINAL | {"review", "paused"}:
                        raise MeshError("This task cannot be paused in its current state.")
                    flow.release_agent(state, task)
                    task.update(status="paused", lease_until=None, reason="Paused by host")
                    emit("task.paused", task["title"], task_id=task["id"])
                elif data.action == "resume_task":
                    if task["status"] != "paused":
                        raise MeshError("Only a paused task can be resumed.")
                    task.update(status="pending", tried=[], reason=None)
                    emit("task.resumed", task["title"], task_id=task["id"])
                elif data.action == "assign":
                    if task["status"] in flow.TERMINAL | {"review", "paused"} or not flow.ready(state, task):
                        raise MeshError("This task is closed or has unfinished dependencies.")
                    agent = state["agents"].get(str(data.agent_id))
                    if agent not in flow.eligible(state, task):
                        raise MeshError("Choose an available worker with matching skills and budget.")
                    flow.release_agent(state, task)
                    task["reviewed"] = True
                    flow.assign(state, task, agent, now, self.offline_after, emit)
            flow.schedule(state, now, self.offline_after, emit)

    def register(self, project, seat, data):
        with self.transaction(project) as (state, now, emit):
            device_id = str(data.device_id)
            previous = state["devices"].get(device_id)
            if previous and previous["owner"] != seat["id"]:
                raise MeshError("Device belongs to another participant.", 403)
            if len(state["devices"]) >= 30 and previous is None:
                raise MeshError("Project device limit reached.", 429)
            state["devices"][device_id] = dict(id=device_id, name=data.name, owner=seat["id"],
                                                participant=seat["name"], status="online", last_seen=now)
            if not previous or previous["status"] != "online":
                emit("device.online", data.name, device_id=device_id)
            for config in data.agents:
                agent = config.model_dump(mode="json")
                prior = state["agents"].get(agent["id"])
                if prior and (prior["owner"] != seat["id"] or prior["device_id"] != device_id):
                    raise MeshError("Agent belongs to another device.", 403)
                if len(state["agents"]) >= 80 and not prior:
                    raise MeshError("Project agent limit reached.", 429)
                if agent["host_worker"] and seat["role"] != "host":
                    raise MeshError("Only a host can register a host worker.", 403)
                if agent["mode"] == "mock" and not state["demo"]:
                    raise MeshError("Mock workers are reserved for demo projects.")
                status = prior["status"] if prior and prior["status"] not in {"offline", "unresponsive"} else "idle"
                if any(task["status"] in flow.ACTIVE and task["agent_id"] == agent["id"] for task in state["tasks"].values()):
                    status = "working"
                state["agents"][agent["id"]] = {
                    **agent, "device_id": device_id, "owner": seat["id"], "participant": seat["name"],
                    "status": status, "last_seen": now, "last_progress": prior["last_progress"] if prior else None,
                    "requests": prior["requests"] if prior else 0,
                    "input_tokens": prior["input_tokens"] if prior else None,
                    "output_tokens": prior["output_tokens"] if prior else None,
                    "cost_usd": prior.get("cost_usd") if prior else None,
                    "unreconciled_usd": prior.get("unreconciled_usd", 0) if prior else 0,
                    "reason": prior["reason"] if prior else None,
                }
                if not prior or prior["status"] != status:
                    emit("agent.registered", config.name, sender_id=agent["id"])
            flow.schedule(state, now, self.offline_after, emit)

    def pulse(self, project, seat, device_id, data):
        with self.transaction(project) as (state, now, emit):
            device = state["devices"].get(device_id)
            if not device or device["owner"] != seat["id"]:
                raise MeshError("Register the device before sending heartbeats.", 403)
            if device["status"] != "online":
                emit("device.online", device["name"], device_id=device_id)
            device.update(last_seen=now, status="online")
            for identifier in data.agent_ids:
                agent = self._agent(state, seat, identifier)
                if agent["device_id"] != device_id:
                    raise MeshError("Agent is not on this device.", 403)
                self._pulse_agent(state, agent, now, emit)
            flow.schedule(state, now, self.offline_after, emit)

    def _pulse_agent(self, state, agent, now, emit):
        agent["last_seen"] = now
        task = next((task for task in state["tasks"].values()
                     if task["agent_id"] == agent["id"] and task["status"] in flow.ACTIVE), None)
        if task and now >= task["lease_until"]:
            flow.flag(state, task, "Assignment lease expired before reconnection", now, emit)
            task = None
        if agent["status"] in {"offline", "unresponsive"}:
            agent["status"] = "working" if task else "idle"
            emit("agent.online", agent["name"], sender_id=agent["id"])
        if task:
            task["lease_until"] = now + self.offline_after

    def progress(self, project, seat, data, finish=False, device_id=None):
        with self.transaction(project) as (state, now, emit):
            agent = self._agent(state, seat, data.agent_id, device_id)
            task = self._task(state, data.task_id)
            if (task["agent_id"] != agent["id"] or task["version"] != data.version
                    or task["status"] not in flow.ACTIVE or now >= task["lease_until"]):
                raise MeshError("Assignment is stale. Keep local changes for review.")
            checkpoint = data.model_dump(mode="json", exclude={"input_tokens", "output_tokens", "cost_usd"})
            # Optional metadata from a manual checkpoint remains useful on completion.
            task["checkpoint"] = {**(task["checkpoint"] or {}), **{
                key: value for key, value in checkpoint.items()
                if value or key == "version" or (key == "files" and data.commit)
            }, "at": now}
            task.update(status="review" if finish else "in_progress", updated_at=now)
            agent["last_progress"] = now
            for key in ("input_tokens", "output_tokens", "cost_usd"):
                if getattr(data, key) is not None:
                    agent[key] = (agent.get(key) or 0) + getattr(data, key)
            if finish:
                flow.release_agent(state, task, reported_cost=data.cost_usd)
                task["lease_until"] = None
            emit("task.review" if finish else "task.checkpoint", data.completed or task["title"],
                 task_id=task["id"], sender_id=agent["id"], version=task["version"])
            flow.schedule(state, now, self.offline_after, emit)

    def error(self, project, seat, data, device_id=None):
        with self.transaction(project) as (state, now, emit):
            agent = self._agent(state, seat, data.agent_id, device_id)
            current = next((task for task in state["tasks"].values() if task["status"] in flow.ACTIVE
                            and task["agent_id"] == agent["id"]), None)
            if current and (str(data.task_id) != current["id"] or data.version != current["version"]):
                raise MeshError("Failure report refers to a stale or missing assignment.")
            if data.task_id is not None and not current:
                raise MeshError("Failure report refers to a closed assignment.")
            self._fail(state, agent, data.reason, now, emit)

    def _fail(self, state, agent, reason, now, emit):
        status = {"quota": "quota_exhausted", "budget": "budget_exhausted",
                  "rate_limit": "rate_limited"}.get(reason, "blocked")
        agent.update(status=status, reason=reason)
        emit("agent." + status, reason.replace("_", " "), sender_id=agent["id"])
        for task in state["tasks"].values():
            if task["agent_id"] == agent["id"] and task["status"] in flow.ACTIVE:
                flow.flag(state, task, reason.replace("_", " "), now, emit)
        flow.schedule(state, now, self.offline_after, emit)

    def recover_agent(self, project, seat, identifier, device_id=None):
        with self.transaction(project) as (state, now, emit):
            agent = self._agent(state, seat, identifier, device_id)
            if not flow.has_budget(agent):
                raise MeshError("Review the configured limits and prior usage before restoring this agent.")
            if agent["status"] == "working":
                raise MeshError("This agent is already working.")
            agent.update(status="idle", reason=None, last_seen=now)
            emit("agent.recovered", agent["name"], sender_id=agent["id"])
            flow.schedule(state, now, self.offline_after, emit)

    def send_message(self, project, seat, data, device_id=None):
        with self.transaction(project) as (state, _, emit):
            agent = self._agent(state, seat, data.sender_id, device_id)
            recipient = state["agents"].get(str(data.recipient_id))
            if data.recipient_id and recipient is None:
                raise MeshError("Recipient is outside this project.", 403)
            if data.task_id:
                self._task(state, data.task_id)
            if data.type == "information.reply":
                if not data.correlation_id or recipient is None:
                    raise MeshError("Replies require an identified request and a direct recipient.")
                self._check_reply(project, agent["id"], recipient["id"], str(data.correlation_id), str(data.message_id))
            emit(data.type, data.text, message_id=str(data.message_id),
                 sender_id=agent["id"], recipient_id=recipient["id"] if recipient else None,
                 task_id=str(data.task_id) if data.task_id else None,
                 correlation_id=str(data.correlation_id) if data.correlation_id else None,
                 audience=[agent["owner"], recipient["owner"]] if recipient else None)

    def _check_reply(self, project, sender, recipient, correlation, message_id):
        with self.engine.connect() as conn:
            original = conn.execute(select(events.c.data).where(
                events.c.project == project, events.c.id == correlation,
            )).scalar_one_or_none()
            if (not original or original["type"] not in {"information.request", "dependency.request"}
                    or original.get("recipient_id") != sender or original.get("sender_id") != recipient):
                raise MeshError("This reply does not match a request addressed to the sender.", 403)
            prior = conn.execute(select(events.c.id).where(
                events.c.project == project, events.c.data["correlation_id"].as_string() == correlation,
                events.c.data["type"].as_string() == "information.reply",
            )).scalar_one_or_none()
            if prior is not None and prior != message_id:
                raise MeshError("This request has already been answered.")

    def tick(self):
        with self.engine.connect() as conn:
            ids = list(conn.execute(select(projects.c.id)).scalars())
        changed = set()
        for project in ids:
            with self.transaction(project) as (state, now, persist):
                def emit(kind, text, **data):
                    changed.add(project)
                    persist(kind, text, **data)

                if state["demo"]:
                    self._tick_demo(state, now, emit)
                flow.health(state, now, self.suspect_after, self.offline_after, emit)
                flow.schedule(state, now, self.offline_after, emit)
        return changed

    def _seed_demo(self, state, owner, now):
        config = [
            ("Nova", "Frontend", ["frontend"], False), ("Atlas", "Backend", ["backend"], False),
            ("Iris", "Database", ["database"], False), ("Pulse", "Testing", ["testing"], False),
            ("Relay", "Host worker", ["frontend", "backend", "database", "testing"], True),
        ]
        for name, role, capabilities, is_host in config:
            device, agent = str(uuid4()), str(uuid4())
            state["devices"][device] = dict(id=device, name=name + " workstation", owner=owner,
                                             participant=name, status="online", last_seen=now)
            state["agents"][agent] = dict(
                id=agent, device_id=device, owner=owner, participant=name, name=name,
                provider="Simulated", model="", budget=8, capabilities=capabilities, host_worker=is_host,
                role=role, mode="mock", status="idle", last_seen=now, last_progress=None,
                requests=0, input_tokens=None, output_tokens=None, reason=None,
            )

    def _tick_demo(self, state, now, emit):
        for agent in state["agents"].values():
            if agent["mode"] != "mock" or agent["id"] in state["demo_disconnected"]:
                continue
            state["devices"][agent["device_id"]].update(last_seen=now, status="online")
            self._pulse_agent(state, agent, now, emit)
        if state["status"] == "running":
            for task in state["tasks"].values():
                agent = state["agents"].get(task["agent_id"])
                if (task["status"] in flow.ACTIVE and agent and agent["mode"] == "mock"
                        and agent["id"] not in state["demo_disconnected"]
                        and agent["status"] == "working" and now - task["updated_at"] >= 5):
                    checkpoint = task["checkpoint"]
                    if not checkpoint or checkpoint["version"] != task["version"]:
                        self._demo_checkpoint(task, agent, now, emit)

    @staticmethod
    def _demo_checkpoint(task, agent, now, emit):
        task["checkpoint"] = {
            "completed": "Simulated first pass completed for " + task["title"].lower(),
            "remaining": "Review behavior and run acceptance checks.",
            "version": task["version"], "at": now, "tests": "Simulated smoke check passed",
        }
        task.update(status="in_progress", updated_at=now)
        agent["last_progress"] = now
        emit("task.checkpoint", task["checkpoint"]["completed"], task_id=task["id"], sender_id=agent["id"])

    def demo(self, project, seat, data):
        self._host(seat)
        with self.transaction(project) as (state, now, emit):
            if not state["demo"]:
                raise MeshError("Simulation controls require a demo project.", 403)
            mock = [agent for agent in state["agents"].values() if agent["mode"] == "mock"]
            atlas = next(agent for agent in mock if agent["name"] == "Atlas")
            nova = next(agent for agent in mock if agent["name"] == "Nova")
            if data.action in {"quota", "rate_limit", "failure"}:
                agent = atlas if data.action == "quota" else nova
                for task in state["tasks"].values():
                    if task["agent_id"] == agent["id"] and task["status"] in flow.ACTIVE and not task["checkpoint"]:
                        self._demo_checkpoint(task, agent, now, emit)
                reason = {"quota": "quota", "rate_limit": "rate_limit", "failure": "process_crash"}[data.action]
                self._fail(state, agent, reason, now, emit)
            elif data.action == "disconnect":
                if nova["id"] not in state["demo_disconnected"]:
                    state["demo_disconnected"].append(nova["id"])
                emit("demo.network_interrupted", nova["name"], sender_id=nova["id"])
            elif data.action == "reconnect":
                state["demo_disconnected"] = []
                for agent in mock:
                    agent.update(status="idle", reason=None)
                self._tick_demo(state, now, emit)
                for task in state["tasks"].values():
                    if task["status"] in flow.ACTIVE and task["agent_id"] in {agent["id"] for agent in mock}:
                        state["agents"][task["agent_id"]]["status"] = "working"
                emit("demo.reconnected", "Simulated workers restored")
            else:
                active_mock = {agent["id"]: agent for agent in mock if agent["id"] not in state["demo_disconnected"]}
                for task in state["tasks"].values():
                    if task["status"] not in flow.ACTIVE or task["agent_id"] not in active_mock:
                        continue
                    agent = active_mock[task["agent_id"]]
                    self._demo_checkpoint(task, agent, now, emit)
                    if data.action == "finish":
                        flow.release_agent(state, task)
                        task.update(status="completed", lease_until=None)
                        emit("task.completed", task["title"], task_id=task["id"], sender_id=agent["id"])
            flow.schedule(state, now, self.offline_after, emit)
