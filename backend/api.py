"""Authenticated project API and browser/connector event transport."""
import asyncio
import json
import logging
from collections import OrderedDict, defaultdict
from contextlib import asynccontextmanager
from pathlib import Path
from secrets import compare_digest
import shutil
from uuid import UUID

from fastapi import APIRouter, FastAPI, Header, HTTPException, Request, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import ValidationError
from sqlalchemy import text

from backend import models as m
from backend import scheduler
from backend.store import MeshError, Store
from connector.providers import discover
from server.connections import Connection
from shared.protocol import MAX_BYTES

logger = logging.getLogger(__name__)
DIST = Path(__file__).resolve().parents[1] / "frontend" / "dist"
COMMANDS = {
    "register": m.RegisterDevice, "heartbeat": m.Pulse, "checkpoint": m.Progress,
    "complete": m.Progress, "error": m.ErrorReport, "recover": UUID, "message": m.Message,
}


def mount_mvp(app: FastAPI, store: Store, deployment_key: str, tick_seconds=1.0) -> None:
    router = APIRouter(prefix="/api/v1")
    subscribers: dict[str, set[asyncio.Event]] = defaultdict(set)
    registered: set[tuple[str, str]] = set()
    limits: OrderedDict[str, Connection] = OrderedDict()

    def wake(project):
        for signal in subscribers.get(project, ()):
            signal.set()

    @app.middleware("http")
    async def protect_api(request: Request, call_next):
        if request.method == "POST" and request.url.path.startswith("/api/"):
            address = request.client.host if request.client else "unknown"
            limit = limits.setdefault(address, Connection())
            limits.move_to_end(address)
            if len(limits) > 256:
                limits.popitem(last=False)
            if not limit.allow_request():
                return JSONResponse({"detail": "Too many requests."}, status_code=429)
            try:
                if not 0 <= int(request.headers.get("content-length", "-1")) <= MAX_BYTES:
                    return JSONResponse({"detail": "Request body must be at most 16 KiB."}, status_code=413)
            except ValueError:
                return JSONResponse({"detail": "Invalid content length."}, status_code=400)
        return await call_next(request)

    @app.exception_handler(MeshError)
    async def mesh_error(_request, error):
        return JSONResponse({"detail": str(error)}, status_code=error.status)

    def authorization(project, header):
        scheme, _, key = (header or "").partition(" ")
        if scheme.lower() != "bearer" or not 16 <= len(key) <= 160:
            raise MeshError("A valid project access key is required.", 403)
        return store.authorize(str(project), key)

    @router.post("/projects", status_code=201)
    async def create(data: m.CreateProject):
        if not compare_digest(deployment_key.encode(), data.deployment_key.encode()):
            raise MeshError("The deployment token is invalid.", 403)
        return store.create(data)

    @router.post("/projects/{project}/join")
    async def join(project: UUID, data: m.JoinProject):
        return store.join(str(project), data)

    @router.get("/projects/{project}")
    async def view(project: UUID, authorization_header: str | None = Header(None, alias="Authorization")):
        return store.view(str(project), authorization(project, authorization_header))

    @router.get("/projects/{project}/history")
    async def history(project: UUID, after: int = 0, token: str | None = Header(None, alias="Authorization")):
        return store.history(str(project), authorization(project, token), after=max(0, after))

    @router.get("/projects/{project}/readiness")
    async def readiness(project: UUID, token: str | None = Header(None, alias="Authorization")):
        identifier = str(project)
        seat = authorization(project, token)
        with store.engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        view = store.view(identifier, seat)
        return {"backend": "ready", "database": "ready", "git": shutil.which("git") is not None,
                "workers": sum(store.clock() - agent["last_seen"] < store.suspect_after for agent in view["agents"]),
                "providers": await discover()}

    @router.get("/projects/{project}/tasks/{task_id}/prompt")
    async def task_prompt(project: UUID, task_id: UUID, token: str | None = Header(None, alias="Authorization")):
        identifier = str(project)
        seat = authorization(project, token)
        view = store.view(identifier, seat)
        task = next((task for task in view["tasks"] if task["id"] == str(task_id)), None)
        if not task:
            raise MeshError("Task was not found.", 404)
        agents = {agent["id"]: agent for agent in view["agents"]}
        owns = agents.get(task["agent_id"], {}).get("owner") == seat["id"]
        if seat["role"] != "host" and not owns:
            raise MeshError("Only the host or current worker can open the assignment prompt.", 403)
        return {"prompt": scheduler.handoff(view, task)}

    @router.post("/projects/{project}/assisted/{action}")
    async def assisted(project: UUID, action: str, data: dict, token: str | None = Header(None, alias="Authorization")):
        identifier = str(project)
        seat = authorization(project, token)
        view = store.view(identifier, seat)
        candidate = next((agent for agent in view["agents"] if agent["id"] == data.get("agent_id")), None)
        if not candidate or candidate["owner"] != seat["id"] or candidate["mode"] not in {"manual", "assisted"}:
            raise MeshError("This action requires your own manual or assisted worker.", 403)
        try:
            if action == "block":
                store.error(identifier, seat, m.ErrorReport.model_validate(data))
            elif action in {"checkpoint", "complete"}:
                store.progress(identifier, seat, m.Progress.model_validate(data), finish=action == "complete")
            else:
                raise MeshError("Unknown assisted action.", 404)
        except ValidationError as error:
            raise MeshError("Invalid assisted report.", 400) from error
        wake(identifier)
        return {"ok": True}

    @router.post("/projects/{project}/invite")
    async def invite(project: UUID, token: str | None = Header(None, alias="Authorization")):
        return {"invite": store.invite(str(project), authorization(project, token))}

    @router.post("/projects/{project}/tasks", status_code=201)
    async def add_task(project: UUID, data: m.TaskInput, token: str | None = Header(None, alias="Authorization")):
        result = store.add_task(str(project), authorization(project, token), data)
        wake(str(project))
        return result

    @router.post("/projects/{project}/plan")
    async def plan(project: UUID, data: m.Plan, token: str | None = Header(None, alias="Authorization")):
        store.import_plan(str(project), authorization(project, token), data)
        wake(str(project))
        return {"ok": True}

    @router.post("/projects/{project}/decisions")
    async def decision(project: UUID, data: m.Decision, token: str | None = Header(None, alias="Authorization")):
        store.record_decision(str(project), authorization(project, token), data)
        wake(str(project))
        return {"ok": True}

    @router.post("/projects/{project}/actions")
    async def action(project: UUID, data: m.HostAction, token: str | None = Header(None, alias="Authorization")):
        store.host_action(str(project), authorization(project, token), data)
        wake(str(project))
        return {"ok": True}

    @router.post("/projects/{project}/demo")
    async def demo(project: UUID, data: m.DemoAction, token: str | None = Header(None, alias="Authorization")):
        store.demo(str(project), authorization(project, token), data)
        wake(str(project))
        return {"ok": True}

    async def read(socket):
        message = await socket.receive()
        if message["type"] == "websocket.disconnect":
            raise WebSocketDisconnect(message.get("code", 1000))
        raw = message.get("text")
        if raw is None:
            raise MeshError("Send a JSON text frame.", 400)
        if len(raw.encode()) > MAX_BYTES:
            raise MeshError("Message exceeds 16 KiB.", 413)
        try:
            value = json.loads(raw)
        except ValueError:
            raise MeshError("Send a JSON object.", 400) from None
        if not isinstance(value, dict):
            raise MeshError("Send a JSON object.", 400)
        return value

    @router.websocket("/projects/{project}/live")
    async def live(socket: WebSocket, project: UUID):
        if sum(map(len, subscribers.values())) >= 96:
            await socket.close(code=1013)
            return
        identifier = str(project)
        signal = asyncio.Event()
        # Count unauthenticated sockets against capacity during the handshake.
        subscribers[identifier].add(signal)
        await socket.accept()
        writer = None
        device_id = None
        lock = asyncio.Lock()

        async def send(data):
            async with lock, asyncio.timeout(5):
                await socket.send_json(data)

        try:
            async with asyncio.timeout(8):
                try:
                    auth = m.Auth.model_validate(await read(socket))
                    seat = store.authorize(identifier, auth.key)
                except (MeshError, ValidationError):
                    await send({"type": "error", "code": "authentication_failed", "fatal": True,
                                "error": "Project authentication rejected. Use this project's participant connector key, not an invitation or deployment token."})
                    raise
            limiter = Connection()

            async def snapshots():
                cursor = auth.after
                while True:
                    signal.clear()
                    snapshot = store.view(identifier, seat)
                    if cursor is not None:
                        while batch := store.history(identifier, seat, after=cursor, limit=60):
                            await send({"type": "replay", "data": batch})
                            cursor = batch[-1]["seq"]
                    if device_id is not None:
                        own = {agent["id"] for agent in snapshot["agents"] if agent["device_id"] == device_id}
                        for task in snapshot["tasks"]:
                            if task["status"] in scheduler.ACTIVE and task["agent_id"] in own:
                                task["handoff"] = scheduler.handoff(snapshot, task)
                    await send({"type": "snapshot", "data": snapshot})
                    if snapshot["events"]:
                        cursor = max(cursor or 0, snapshot["events"][-1]["seq"])
                    try:
                        async with asyncio.timeout(4):
                            await signal.wait()
                    except TimeoutError:
                        pass

            writer = asyncio.create_task(snapshots())
            while not writer.done():
                message = await read(socket)
                request_id = str(message.get("request_id", ""))[:80]
                try:
                    if not limiter.allow_request():
                        await send({"type": "error", "request_id": request_id, "error": "Rate limit exceeded."})
                        await socket.close(code=1008)
                        return
                    command = message.get("type")
                    if not isinstance(command, str) or command not in COMMANDS:
                        raise MeshError("Unknown connector command.", 400)
                    if command != "register" and device_id is None:
                        raise MeshError("Register this socket as a device first.", 403)
                    payload = message.get("data", {})
                    if command == "recover":
                        store.recover_agent(identifier, seat, UUID(str(payload)), device_id)
                    else:
                        data = COMMANDS[command].model_validate(payload)
                        if command == "register":
                            requested = str(data.device_id)
                            if device_id is not None and device_id != requested:
                                raise MeshError("One connection can register one device.", 403)
                            if device_id is None and (identifier, requested) in registered:
                                raise MeshError("The device is already connected.", 409)
                            store.register(identifier, seat, data)
                            device_id = requested
                            registered.add((identifier, device_id))
                        elif command == "heartbeat":
                            store.pulse(identifier, seat, device_id, data)
                        elif command in {"checkpoint", "complete"}:
                            store.progress(identifier, seat, data, finish=command == "complete", device_id=device_id)
                        elif command == "error":
                            store.error(identifier, seat, data, device_id)
                        else:
                            store.send_message(identifier, seat, data, device_id)
                    await send({"type": "ack", "request_id": request_id})
                    if command != "heartbeat":
                        wake(identifier)
                except (MeshError, ValidationError, ValueError) as error:
                    if isinstance(error, ValidationError):
                        fields = [f"{'.'.join(map(str, item['loc']))}: {item['type']}"
                                  for item in error.errors(include_input=False)[:6]]
                        detail = "Invalid connector payload. " + "; ".join(fields)
                    else:
                        detail = str(error) if isinstance(error, MeshError) else "Invalid connector payload."
                    await send({"type": "error", "request_id": request_id, "error": detail,
                                "fatal": command == "register"})
        except (MeshError, ValidationError):
            await socket.close(code=1008)
        except (TimeoutError, WebSocketDisconnect, OSError):
            pass
        finally:
            if device_id is not None:
                registered.discard((identifier, device_id))
            subscribers[identifier].discard(signal)
            if not subscribers[identifier]:
                del subscribers[identifier]
            if writer:
                writer.cancel()
                await asyncio.gather(writer, return_exceptions=True)

    async def monitor():
        while True:
            try:
                for identifier in store.tick():
                    wake(identifier)
            except Exception:
                logger.exception("Liveness check failed")
            await asyncio.sleep(tick_seconds)

    previous = app.router.lifespan_context

    @asynccontextmanager
    async def lifespan(application):
        async with previous(application):
            worker = asyncio.create_task(monitor())
            try:
                yield
            finally:
                worker.cancel()
                await asyncio.gather(worker, return_exceptions=True)
                store.engine.dispose()

    app.router.lifespan_context = lifespan
    app.include_router(router)
    if DIST.is_dir():
        app.mount("/assets", StaticFiles(directory=DIST / "assets"), name="dashboard_assets")

    @app.get("/")
    async def dashboard():
        if (DIST / "index.html").is_file():
            return FileResponse(DIST / "index.html")
        return JSONResponse({"status": "ok", "dashboard": "Build frontend with npm run build, then restart."})
