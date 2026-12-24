"""Exercise real connector processes, local Git and the provider stream contract."""
import asyncio
import json
import os
from contextlib import AsyncExitStack
from pathlib import Path
from secrets import token_hex
import shutil
import sys
from uuid import uuid4

import httpx
import pytest

from backend.api import mount_mvp
from backend.store import Store
from connector.adapters import AdapterError, CodexAdapter, classify
from connector.workspace import Worktrees, WorkspaceError, git
from server.app import create_app
from test_mesh import running_server


def test_four_connector_processes_and_multiple_agents_on_one_device(tmp_path):
    async def scenario():
        token = token_hex(32)
        app = create_app(token)
        mount_mvp(app, Store(tmp_path / "network.sqlite3"), token)
        async with running_server(app) as ws, httpx.AsyncClient() as http, AsyncExitStack() as stack:
            base = ws.replace("ws://", "http://").removesuffix("/ws")
            response = await http.post(base+"/api/v1/projects", json={
                "name":"Team", "prompt":"Coordinate development", "deployment_key":token,
            })
            assert response.status_code == 201, response.text
            host = response.json()
            project = host["project_id"]
            path = f"{base}/api/v1/projects/{project}"
            headers = {"Authorization":"Bearer "+host["key"]}
            processes = []

            async def launch(index, capabilities):
                joined = await http.post(path+"/join", json={"participant":f"Person {index}","invite":host["invite"]})
                assert joined.status_code == 200
                profile = dict(device_id=str(uuid4()), name=f"Laptop {index}", agents=[
                    {"id":str(uuid4()),"name":f"Worker-{index}-{skill}","provider":"Manual",
                     "capabilities":[skill],"mode":"manual"} for skill in capabilities
                ])
                filename = tmp_path / f"device-{index}.json"
                filename.write_text(json.dumps(profile), encoding="utf-8")
                process = await asyncio.create_subprocess_exec(
                    sys.executable, "-u", "-m", "connector", "--headless", "--config", str(filename),
                    "--server", base, "--project", project,
                    env={**os.environ, "AGENTMESH_PROJECT_KEY":joined.json()["key"]},
                    stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.STDOUT,
                )
                processes.append(process)
                async def close():
                    if process.returncode is None:
                        process.terminate()
                    await process.communicate()
                stack.push_async_callback(close)
                async with asyncio.timeout(12):
                    for _ in range(20):
                        line = await process.stdout.readline()
                        assert line, "Connector exited before registration"
                        if b"Connected. Registered" in line:
                            return
                    pytest.fail("Connector failed to report registration")
            for index, skills in enumerate((
                ("frontend","review"), ("backend",), ("database",), ("testing",),
            )):
                await launch(index, skills)
            data = (await http.get(path, headers=headers)).json()
            assert len(data["devices"]) == 4 and len(data["agents"]) == 5
            assert sum(agent["device_id"] == data["devices"][0]["id"] for agent in data["agents"]) == 2
            assert (await http.post(path+"/actions",headers=headers,json={"action":"start"})).status_code == 200
            async with asyncio.timeout(8):
                while True:
                    line = await processes[1].stdout.readline()
                    assert line
                    if b"Assignment v1" in line and b"Implement the task API" in line:
                        break
    asyncio.run(scenario())


async def initialize_repo(root: Path):
    root.mkdir()
    await git(root, "init", "--quiet")
    (root / "README.md").write_text("Synthetic AgentMesh test repository.\n", encoding="utf-8")
    await git(root, "add", "README.md")
    await git(root, "-c", "user.name=AgentMesh Test", "-c", "user.email=agentmesh@example.invalid",
              "commit", "--quiet", "-m", "Test fixture")


@pytest.mark.skipif(not shutil.which("git"), reason="Git is required for worktree coverage.")
def test_worktrees_use_separate_branches_and_verify_checkpoint(tmp_path):
    async def scenario():
        repo = tmp_path / "repo"
        await initialize_repo(repo)
        worktrees = Worktrees(repo, tmp_path / "worktrees", str(uuid4()))
        task = {"id":str(uuid4()),"version":1,"checkpoint":None}
        first = await worktrees.prepare(task)
        (first/"only-first.txt").write_text("Preserve for manual review", encoding="utf-8")
        checkpoint = await worktrees.checkpoint(first)
        assert checkpoint["files"] == ["only-first.txt"]
        assert await worktrees.prepare(task) == first
        second = await worktrees.prepare({**task,"version":2,"checkpoint":checkpoint})
        assert first != second and not (second/"only-first.txt").exists()
        assert checkpoint["branch"] != (await worktrees.checkpoint(second))["branch"]
        with pytest.raises(WorkspaceError, match="missing locally"):
            await worktrees.prepare({**task,"version":3,"checkpoint":{"commit":"a"*40}})
    asyncio.run(scenario())


def test_codex_stream_contract_and_credential_filter(tmp_path, monkeypatch):
    wrapper = tmp_path / "provider.py"
    wrapper.write_text(
        "import json, os, sys\n"
        "assert 'AGENTMESH_PROJECT_KEY' not in os.environ\n"
        "assert sys.stdin.read() == 'Synthetic task'\n"
        "print(json.dumps({'type':'item.completed','item':{'type':'agent_message','text':'Verified implementation'}}))\n"
        "print(json.dumps({'type':'turn.completed','usage':{'input_tokens':22,'output_tokens':9}}))\n",
        encoding="utf-8",
    )
    monkeypatch.setenv("AGENTMESH_PROJECT_KEY", token_hex(24))
    launch = asyncio.create_subprocess_exec
    async def fake_process(executable, *args, **kwargs):
        if args == ("exec", "--help"):
            return await launch(sys.executable, "-c", "print('--json --sandbox --ephemeral --no-subagents --output-schema')", **kwargs)
        assert "--json" in args and "--sandbox" in args and "workspace-write" in args
        assert args[-1] == "-"
        return await launch(sys.executable, str(wrapper), **kwargs)
    monkeypatch.setattr(asyncio, "create_subprocess_exec", fake_process)
    result = asyncio.run(CodexAdapter("codex").run("Synthetic task", tmp_path))
    assert result.summary == "Verified implementation"
    assert (result.input_tokens,result.output_tokens) == (22,9)
    assert classify("usage_limit_reached") == "quota"
    assert classify("429 Too Many Requests") == "rate_limit"


@pytest.mark.skipif(os.getenv("AGENTMESH_LIVE_CODEX") != "1", reason="Opt-in smoke test uses authorized Codex allowance.")
def test_live_codex_cli(tmp_path):
    async def scenario():
        repo = tmp_path / "codex-smoke"
        await initialize_repo(repo)
        executable = shutil.which("codex")
        assert executable, "Install and authenticate Codex first."
        adapter = CodexAdapter(executable, timeout=50, read_only=True)
        try:
            result = await adapter.run("This is a connectivity test. Reply with AGENTMESH_OK only.", repo)
        except AdapterError as error:
            pytest.fail(f"Codex smoke check failed ({error.reason}): {error}")
        assert "AGENTMESH_OK" in result.summary
    asyncio.run(scenario())
