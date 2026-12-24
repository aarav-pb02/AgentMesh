"""Live connector execution smoke test. Explicit operator approval is required."""
import asyncio
import os
import sys
from secrets import token_hex
from uuid import uuid4

import pytest

from backend.api import mount_mvp
from backend.models import CreateProject, HostAction, Plan
from backend.store import Store
from connector.providers import resolve_tool
from connector.session import DeviceConnector
from connector.workspace import Worktrees, WorkspaceError, git
from server.app import create_app
from test_connector import initialize_repo
from test_mesh import running_server


@pytest.mark.skipif(os.getenv("AGENTMESH_LIVE_WORKER") not in {"codex", "claude"},
                    reason="Live coding tests require explicit provider usage approval.")
def test_live_provider_execution(tmp_path):
    mode = os.environ["AGENTMESH_LIVE_WORKER"]
    executable = resolve_tool(mode)
    assert executable, f"No runnable {mode} executable"
    asyncio.run(verify_worker(tmp_path, mode, executable))


def test_no_usage_provider_execution(tmp_path):
    fixture = tmp_path / "provider_fixture.py"
    files = [
        {"path": "probe.py", "content": "def add(a, b):\n    return a + b\n"},
        {"path": "test_probe.py", "content": "from probe import add\nassert add(2, 3) == 5\n"},
    ]
    fixture.write_text(
        "import json, sys\n"
        "if '--help' in sys.argv:\n    print('--json --sandbox --ephemeral --no-subagents --output-schema'); sys.exit()\n"
        "assert 'read-only' in sys.argv and '--output-schema' in sys.argv\n"
        "assert 'probe.py' in sys.stdin.read()\n"
        f"files = {files!r}\n"
        "result = json.dumps(dict(summary='Wrote the function and test.', blocked=False, files=files))\n"
        "print(json.dumps(dict(type='item.completed', item=dict(type='agent_message', text=result))))\n"
        "print(json.dumps(dict(type='turn.completed', usage=dict(input_tokens=30, output_tokens=15))))\n",
        encoding="utf-8",
    )
    asyncio.run(verify_worker(tmp_path, "codex", (sys.executable, str(fixture))))


async def verify_worker(tmp_path, mode, executable):
    async def verify():
        repo = tmp_path / "repo"
        await initialize_repo(repo)
        deployment = token_hex(32)
        store = Store(tmp_path / "mesh.sqlite3")
        host = store.create(CreateProject(name="Disposable check", prompt="Verify one tiny Python function.",
                                          deployment_key=deployment))
        project = host["project_id"]
        seat = store.authorize(project, host["key"])
        store.import_plan(project, seat, Plan(tasks=[{
            "key": "probe", "title": "Write a Python addition function",
            "description": "Create probe.py with add(a, b) and test_probe.py importing add and asserting add(2, 3) == 5.",
            "acceptance": "Both files exist and python test_probe.py exits successfully.",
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
                assert (workspace / "probe.py").is_file() and (workspace / "test_probe.py").is_file()
                process = await asyncio.create_subprocess_exec(sys.executable, "-B", "test_probe.py", cwd=workspace,
                    stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE)
                async with asyncio.timeout(6):
                    stdout, stderr = await process.communicate()
                assert process.returncode == 0, stderr.decode(errors="replace")
                assert {"probe.py", "test_probe.py"} <= set(task["checkpoint"]["files"])
                assert task["checkpoint"]["commit_scope"] == "uncommitted"
                with pytest.raises(WorkspaceError, match="already invoked"):
                    Worktrees(repo, tmp_path / "worktrees", project).claim_invocation(task)
                await git(workspace, "add", "--", "probe.py", "test_probe.py")
                await git(workspace, "-c", "user.name=AgentMesh Test", "-c", "user.email=agentmesh@example.invalid",
                          "commit", "-m", "Save verified checkpoint")
                checkpoint = await worktrees.checkpoint(workspace)
                recovered = await worktrees.prepare({**task, "version": task["version"] + 1, "checkpoint": checkpoint})
                assert (recovered / "probe.py").read_text(encoding="utf-8") == (workspace / "probe.py").read_text(encoding="utf-8")
                assert any(item["type"] == "task.review" for item in view["events"])
                if mode == "codex":
                    assert view["agents"][0]["output_tokens"] is not None
                store.host_action(project, seat, HostAction(action="approve", task_id=task["id"]))
                assert store.view(project, seat)["status"] == "completed"
            finally:
                local.cancel()
                await asyncio.gather(local, return_exceptions=True)
    await verify()
