"""Live connector execution smoke test. Explicit operator approval is required."""
import asyncio
import os
from secrets import token_hex
import shutil
from uuid import uuid4

import pytest

from backend.api import mount_mvp
from backend.models import CreateProject, HostAction, Plan
from backend.store import Store
from connector.providers import resolve_tool
from connector.session import DeviceConnector
from connector.workspace import Worktrees
from server.app import create_app
from test_connector import initialize_repo
from test_mesh import running_server


@pytest.mark.skipif(os.getenv("AGENTMESH_LIVE_WORKER") not in {"codex", "claude"},
                    reason="Live coding tests require explicit provider usage approval.")
def test_live_provider_execution(tmp_path):
    async def verify():
        mode = os.environ["AGENTMESH_LIVE_WORKER"]
        executable = resolve_tool(mode)
        assert executable, f"No runnable {mode} executable"
        repo = tmp_path / "repo"
        await initialize_repo(repo)
        deployment = token_hex(32)
        store = Store(tmp_path / "mesh.sqlite3")
        host = store.create(CreateProject(name="Disposable check", prompt="Verify one tiny Node program.",
                                          deployment_key=deployment))
        project = host["project_id"]
        seat = store.authorize(project, host["key"])
        store.import_plan(project, seat, Plan(tasks=[{
            "key": "probe", "title": "Write one Node test file",
            "description": "Create only mesh_probe.cjs. Define add(a, b), assert add(2, 3) equals 5 using node:assert/strict, and print AGENTMESH_FILE_OK. Do not commit or push.",
            "acceptance": "mesh_probe.cjs exists and running node mesh_probe.cjs prints AGENTMESH_FILE_OK.",
            "capabilities": ["backend"],
        }]))
        app = create_app(deployment)
        mount_mvp(app, store, deployment)
        worktrees = Worktrees(repo, tmp_path / "worktrees", project)
        config = {"device_id":str(uuid4()),"name":"Disposable worker","agents":[{
            "id":str(uuid4()),"name":"Provider check","provider":mode,"mode":mode,
                "capabilities":["backend"],"budget":1,
                **({"execution":"propose_files"} if mode == "codex" else {}),
        }]}
        logs = []
        async with running_server(app) as url:
            worker = DeviceConnector(url.removesuffix("/ws")+f"/api/v1/projects/{project}/live",
                                     host["key"], config, worktrees, {mode:executable}, display=logs.append, heartbeat=2)
            local = asyncio.create_task(worker.run())
            try:
                async with asyncio.timeout(25):
                    while not store.view(project, seat)["agents"]:
                        await asyncio.sleep(.15)
                store.host_action(project, seat, HostAction(action="start"))
                async with asyncio.timeout(105):
                    while True:
                        view = store.view(project, seat)
                        task = view["tasks"][0]
                        if task["status"] == "review":
                            break
                        if task["status"] in {"flagged","failed"}:
                            pytest.fail(f"Provider reported {task['reason']}. " + " ".join(logs[-3:]))
                        await asyncio.sleep(.25)
                workspace = await worktrees.prepare(task)
                probe = workspace / "mesh_probe.cjs"
                assert probe.is_file(), "The provider reported completion without writing the requested file."
                node = shutil.which("node")
                assert node
                process = await asyncio.create_subprocess_exec(node, str(probe), cwd=workspace,
                    stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE)
                async with asyncio.timeout(6):
                    stdout, stderr = await process.communicate()
                assert process.returncode == 0 and b"AGENTMESH_FILE_OK" in stdout, stderr.decode(errors="replace")
                assert "mesh_probe.cjs" in task["checkpoint"]["files"]
                assert any(item["type"] == "task.review" for item in view["events"])
                if mode == "codex":
                    assert view["agents"][0]["output_tokens"] is not None
                store.host_action(project, seat, HostAction(action="approve", task_id=task["id"]))
                assert store.view(project, seat)["status"] == "completed"
            finally:
                local.cancel()
                await asyncio.gather(local, return_exceptions=True)
    asyncio.run(verify())
