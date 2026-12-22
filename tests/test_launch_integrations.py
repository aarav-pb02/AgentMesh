"""Provider fixtures, bounded proposals, mailbox, and spending recovery."""
import asyncio
import json
import sys
from uuid import uuid4

import pytest

from backend import models as m
from backend.store import MeshError
from connector.adapters import AntigravityAdapter, ClaudeAdapter, CodexFilesAdapter, classify
from connector.changes import FileProposal, write_proposal
from connector.mail import parse_outbox
from connector.workspace import WorkspaceError
from test_orchestration import action, mesh, register, task


def test_claude_stream_preserves_cost_and_disables_shell(tmp_path, monkeypatch):
    script = tmp_path / "fake.py"
    script.write_text(
        "import json, os, sys\n"
        "assert 'AGENTMESH_PROJECT_KEY' not in os.environ\n"
        "assert sys.stdin.read() == 'Local fixture task'\n"
        "print(json.dumps({'type':'assistant','message':{'content':[{'type':'tool_use','name':'Write'}]}}))\n"
        "print(json.dumps({'type':'result','subtype':'success','result':'Implemented','is_error':False,"
        "'total_cost_usd':0.012,'usage':{'input_tokens':9,'output_tokens':5}}))\n", encoding="utf-8")
    launch = asyncio.create_subprocess_exec
    async def redirected(executable, *args, **kwargs):
        assert "--max-budget-usd" in args and "0.05" in args
        assert "--permission-mode" in args and "acceptEdits" in args
        assert "Bash" not in " ".join(args)
        return await launch(sys.executable, str(script), **kwargs)
    monkeypatch.setattr(asyncio, "create_subprocess_exec", redirected)
    monkeypatch.setenv("AGENTMESH_PROJECT_KEY", "private-fixture-value")
    updates = []
    async def progress(text):
        updates.append(text)
    result = asyncio.run(ClaudeAdapter("claude", budget_usd=.05).run("Local fixture task", tmp_path, progress=progress))
    assert (result.summary,result.input_tokens,result.output_tokens,result.cost_usd) == ("Implemented",9,5,.012)
    assert updates
    assert classify("HTTP 401 unauthorized") == "authentication"
    assert classify("503 Service Unavailable") == "service_failure"
    assert classify("connection reset") == "network_failure"


def test_antigravity_uses_documented_stream_envelope():
    adapter = AntigravityAdapter("agy")
    assert json.loads(adapter.encode_prompt("Fixture")) == {"event":"user","message":{"content":"Fixture"}}
    assert "--sandbox" in adapter.arguments()
    state = {}
    adapter.consume({"event":"result","result":{"status":"SUCCESS","response":"Ready","usage":{"input_tokens":4}}}, state)
    assert state == {"summary":"Ready","usage":{"input_tokens":4}}


def test_structured_file_proposal_checks_all_paths_before_writing(tmp_path):
    def proposed(paths):
        return FileProposal(summary="Fixture complete",blocked=False,
            files=[{"path":path,"content":"allowed only in the assigned worktree"} for path in paths])
    for path in ("../local", ".git/config", "C:/outside", "folder/.env", "folder/aux.txt", "dir//nested.txt"):
        with pytest.raises(WorkspaceError):
            write_proposal(tmp_path, proposed(["valid.txt", path]))
        assert not (tmp_path/"valid.txt").exists()
    for paths in (["same.txt","SAME.txt"], ["dir/a.txt","dir"]):
        with pytest.raises(WorkspaceError, match="conflicting"):
            write_proposal(tmp_path, proposed(paths))
    assert write_proposal(tmp_path, proposed(["app/one.py","two.py"])) == ["app/one.py","two.py"]
    assert (tmp_path/"app"/"one.py").read_text(encoding="utf-8").startswith("allowed")


def test_codex_proposal_stream_writes_files_without_provider_usage(tmp_path, monkeypatch):
    script = tmp_path / "fake.py"
    script.write_text(
        "import json, sys\n"
        "assert 'Return complete UTF-8 file contents' in sys.stdin.read()\n"
        "proposal = json.dumps({'summary':'Done','blocked':False,'files':[{'path':'probe.cjs','content':'console.log(5);'}]})\n"
        "print(json.dumps({'type':'item.completed','item':{'type':'agent_message','text':proposal}}))\n"
        "print(json.dumps({'type':'turn.completed','usage':{'input_tokens':10,'output_tokens':6}}))\n",
        encoding="utf-8")
    launch = asyncio.create_subprocess_exec
    async def redirected(executable, *args, **kwargs):
        assert "read-only" in args and "--output-schema" in args
        assert "--dangerously-bypass-approvals-and-sandbox" not in args
        return await launch(sys.executable, str(script), **kwargs)
    monkeypatch.setattr(asyncio, "create_subprocess_exec", redirected)
    result = asyncio.run(CodexFilesAdapter("codex").run("Write one fixture file", tmp_path))
    assert (tmp_path/"probe.cjs").read_text(encoding="utf-8") == "console.log(5);"
    assert result.output_tokens == 6


def test_agent_mail_deduplicates_and_limits_correlated_replies(mesh):
    store, _, session, project, host = mesh
    _, (sender,recipient) = register(store,project,host,
        ("Builder",["backend"],False,None),("UI",["frontend"],False,None))
    request_id = uuid4()
    store.send_message(project,host,m.Message(message_id=request_id,sender_id=sender,recipient_id=recipient,
                                              type="information.request",text="What is the JSON contract?"))
    assignment = str(uuid4())
    compact = json.dumps([{"kind":"information.reply","recipient_id":sender,"correlation_id":str(request_id),"text":"Use id and title."}])
    summary, first = parse_outbox("Done\nAGENTMESH_MESSAGES="+compact,assignment,2)
    assert summary == "Done" and first == parse_outbox("Done\nAGENTMESH_MESSAGES="+compact,assignment,2)[1]
    reply = m.Message(sender_id=recipient, **first[0])
    store.send_message(project,host,reply)
    store.send_message(project,host,reply)
    with pytest.raises(MeshError, match="already been answered"):
        store.send_message(project,host,reply.model_copy(update={"message_id":uuid4()}))
    with pytest.raises(MeshError, match="does not match"):
        store.send_message(project,host,reply.model_copy(update={"correlation_id":uuid4()}))
    assert [e["type"] for e in store.history(project,host)].count("information.reply") == 1


def test_unreported_cost_keeps_reservation_and_triggers_fallback(mesh):
    store, _, _, project, host = mesh
    first = uuid4()
    store.register(project,host,m.RegisterDevice(device_id=uuid4(),name="Claude workstation",agents=[
       dict(id=first,name="Claude",provider="Claude Code",mode="claude",capabilities=["backend"],spend_limit_usd=.20)
    ]))
    _, (fallback,) = register(store,project,host,("Relay",["backend"],True,None))
    action(store,project,host,"start")
    current = task(store,project,host)
    assert current["agent_id"] == str(first) and current["provider_budget_usd"] == .20
    store.error(project,host,m.ErrorReport(agent_id=first,task_id=current["id"],version=current["version"],reason="network_failure"))
    view = store.view(project,host)
    assert next(item for item in view["agents"] if item["id"] == str(first))["unreconciled_usd"] == .20
    assert task(store,project,host)["agent_id"] == fallback
    with pytest.raises(MeshError, match="prior usage"):
        store.recover_agent(project,host,first)
