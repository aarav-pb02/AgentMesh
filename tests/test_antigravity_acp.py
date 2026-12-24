"""Real local stdio pipes, fake ACP agent; never starts an AI provider."""
import asyncio
import json
import sys
from uuid import uuid4

import pytest

from connector.adapters import AdapterError, AntigravityAdapter
from connector.providers import antigravity_compatible, resolve_tool
from connector.session import DeviceConnector


def fixture_cli(tmp_path, mode="success"):
    script = tmp_path / "fake_acp.py"
    script.write_text("MODE = " + repr(mode) + "\n" + r'''
import json, os, sys
from pathlib import Path
if '--version' in sys.argv:
    print('Antigravity 1.6.4' if MODE != 'old' else 'Antigravity 1.5.0')
    sys.exit()
if '--help' in sys.argv:
    print('acp --stdio --sandbox')
    sys.exit()
assert sys.argv[1:] == ['acp','--stdio','--sandbox']
assert 'AGENTMESH_PROJECT_KEY' not in os.environ
def send(value):
    print(json.dumps(dict(jsonrpc='2.0', **value)), flush=True)
def reply(event, result):
    send(dict(id=event['id'], result=result))
def finish(event):
    if MODE == 'empty':
        reply(event, {'stopReason':'end_turn'})
        return
    text = 'Implemented\nAGENTMESH_MESSAGES=' + json.dumps([{'kind':'information.request','recipient_id':'11111111-1111-4111-8111-111111111111','text':'Contract ready'}])
    send(dict(method='session/update', params={'sessionId':'session-A' if MODE != 'wrong_session' else 'other',
        'update':{'sessionUpdate':'agent_message_chunk','content':{'type':'text','text':text}}}))
    send(dict(method='session/update', params={'sessionId':'session-A',
        'update':{'sessionUpdate':'usage_update','used':500,'size':1000,'cost':{'amount':0.01,'currency':'USD'}}}))
    reply(event, {'stopReason':'end_turn' if MODE != 'refused' else 'refusal'})
turn = None
for line in sys.stdin:
    event = json.loads(line)
    method = event.get('method')
    if method == 'initialize':
        assert event['params']['protocolVersion'] == 1
        assert event['params']['clientCapabilities'] == {}
        reply(event, {'protocolVersion':2 if MODE == 'wrong_version' else 1})
    elif method == 'session/new':
        assert Path(event['params']['cwd']).resolve() == Path.cwd()
        assert event['params']['mcpServers'] == []
        reply(event, {'sessionId':'session-A'})
    elif method == 'session/prompt':
        assert event['params']['sessionId'] == 'session-A'
        assert event['params']['prompt'][0]['type'] == 'text'
        turn = event
        counter = Path('prompt-count')
        counter.write_text(str(int(counter.read_text()) + 1) if counter.exists() else '1')
        if MODE in ('quota','auth'):
            send(dict(id=event['id'], error={'code':-32001,'message':('quota exceeded' if MODE == 'quota' else 'Authentication required') + ' secret-fixture'}))
        elif MODE == 'exit':
            sys.exit(1)
        elif MODE in ('cancel','timeout'):
            Path('prompt-started').touch()
        elif MODE == 'permission':
            send(dict(id='permission-1', method='session/request_permission', params={
                'sessionId':'session-A','toolCall':{'toolCallId':'tool-1','title':'Run tests'},
                'options':[{'optionId':'yes','kind':'allow_once','name':'Allow once'},
                           {'optionId':'always','kind':'allow_always','name':'Always allow'}]}))
        elif MODE == 'unsupported':
            send(dict(id='fs-1', method='fs/write_text_file', params={'path':'outside'}))
        else:
            finish(event)
    elif method == 'session/cancel':
        assert event['params']['sessionId'] == 'session-A'
        Path('cancel-received').touch()
        reply(turn, {'stopReason':'cancelled'})
    elif event.get('id') == 'permission-1':
        Path('permission-result.json').write_text(json.dumps(event))
        finish(turn)
    elif event.get('id') == 'fs-1':
        assert event['error']['code'] == -32601
        finish(turn)
''', encoding="utf-8")
    return (sys.executable, str(script))


def test_success_progress_usage_and_mail(tmp_path, monkeypatch):
    monkeypatch.setenv("AGENTMESH_PROJECT_KEY", "secret-fixture")
    updates = []
    async def progress(text):
        updates.append(text)
    result = asyncio.run(AntigravityAdapter(fixture_cli(tmp_path)).run("Implement", tmp_path, progress=progress))
    assert "Implemented" in result.summary and "AGENTMESH_MESSAGES=" in result.summary
    assert result.cost_usd == .01
    assert result.input_tokens is None  # ACP context size is not billed input usage.
    assert updates


@pytest.mark.parametrize("mode,reason", [
    ("old", "process_crash"), ("wrong_version", "provider_error"),
    ("wrong_session", "provider_error"), ("quota", "quota"), ("auth", "authentication"),
    ("exit", "process_crash"), ("empty", "provider_error"), ("refused", "provider_error")])
def test_failure_is_classified_without_diagnostics(tmp_path, mode, reason):
    with pytest.raises(AdapterError) as caught:
        asyncio.run(AntigravityAdapter(fixture_cli(tmp_path, mode)).run("Task", tmp_path))
    assert caught.value.reason == reason
    assert "secret-fixture" not in str(caught.value)


@pytest.mark.parametrize("decision,success", [(None, False), ("yes", True), ("always", False)])
def test_permission_requires_explicit_allow_once(tmp_path, decision, success):
    async def approve(tool, options):
        assert tool["toolCallId"] == "tool-1"
        return decision
    async def scenario():
        adapter = AntigravityAdapter(fixture_cli(tmp_path, "permission"))
        if success:
            await adapter.run("Task", tmp_path, permission=approve)
        else:
            with pytest.raises(AdapterError, match="approval"):
                await adapter.run("Task", tmp_path, permission=approve if decision else None)
    asyncio.run(scenario())
    result = json.loads((tmp_path / "permission-result.json").read_text())["result"]["outcome"]
    assert result == ({"outcome":"selected","optionId":"yes"} if success else {"outcome":"cancelled"})


@pytest.mark.parametrize("mode", ["cancel", "timeout"])
def test_cancellation_and_timeout_notify_agent(tmp_path, mode):
    async def scenario():
        adapter = AntigravityAdapter(fixture_cli(tmp_path, mode), timeout=.5 if mode == "timeout" else 10)
        task = asyncio.create_task(adapter.run("Task", tmp_path))
        if mode == "cancel":
            async with asyncio.timeout(5):
                while not (tmp_path / "prompt-started").exists():
                    await asyncio.sleep(.02)
            task.cancel()
            with pytest.raises(asyncio.CancelledError):
                await task
        else:
            with pytest.raises(AdapterError, match="timed out"):
                await task
    asyncio.run(scenario())
    assert (tmp_path / "cancel-received").exists()


def test_no_client_filesystem_capability(tmp_path):
    asyncio.run(AntigravityAdapter(fixture_cli(tmp_path, "unsupported")).run("Task", tmp_path))
    assert not (tmp_path / "outside").exists()


def test_executable_override_and_local_compatibility(tmp_path, monkeypatch):
    executable = tmp_path / "agy.exe"
    executable.touch()
    monkeypatch.setenv("AGENTMESH_AGY_EXECUTABLE", str(executable))
    assert resolve_tool("agy") == (str(executable),)
    assert asyncio.run(antigravity_compatible(fixture_cli(tmp_path)))
    monkeypatch.setenv("AGENTMESH_AGY_EXECUTABLE", "relative.exe")
    assert resolve_tool("agy") is None


@pytest.mark.parametrize("mode", ["success", "quota"])
def test_native_assignment_routes_mail_and_completes(tmp_path, mode):
    identifier, task_id = str(uuid4()), str(uuid4())
    class Worktrees:
        async def prepare(self, task): return tmp_path
        async def verify(self, path, task): assert path == tmp_path
        def claim_invocation(self, task): pass
        async def checkpoint(self, path): return {}
    connector = DeviceConnector("ws://fixture", "private-fixture", {"agents":[{
        "id":identifier,"name":"AGY","mode":"antigravity"}]}, Worktrees(),
        {"antigravity":fixture_cli(tmp_path, mode)}, display=lambda text: None)
    commands = []
    async def command(kind, payload): commands.append((kind, payload))
    connector.command = command
    asyncio.run(connector._execute(identifier, {"id":task_id,"version":1,"title":"Task","handoff":"Implement"}))
    assert (tmp_path / "prompt-count").read_text() == "1"
    if mode == "quota":
        assert commands[-1][0] == "error" and commands[-1][1]["reason"] == "quota"
        assert not any(kind == "complete" for kind, _ in commands)
        return
    message = next(payload for kind,payload in commands if kind == "message")
    assert message["sender_id"] == identifier and message["task_id"] == task_id
    assert message["text"] == "Contract ready"
    assert commands[-1][0] == "complete"


def test_terminal_approval_is_local_and_expires():
    async def scenario():
        connector = DeviceConnector("ws://fixture", "secret", {"agents":[]}, display=lambda text: None)
        options = [{"optionId":"yes","kind":"allow_once"}]
        assert await connector.request_permission({}, options) is None
        connector.interactive_permissions = True
        job = asyncio.create_task(connector.request_permission({}, options))
        await asyncio.sleep(0)
        token = next(iter(connector.permissions))
        connector.decide_permission(token, True)
        assert await job == "yes"
        assert not connector.permissions
    asyncio.run(scenario())


def test_outside_workspace_permission_is_never_approved(tmp_path):
    from connector.acp import ACPClient
    class Process:
        pass
    async def scenario():
        called = []
        async def approve(tool, options):
            called.append(tool)
            return "yes"
        client = ACPClient(Process(), tmp_path, permission=approve)
        client.session = "session-A"
        responses = []
        async def send(value): responses.append(value)
        client.send = send
        await client.permission_request({"id":"p", "params":{
            "sessionId":"session-A", "toolCall":{"locations":[{"path":str(tmp_path.parent / "outside")}]},
            "options":[{"optionId":"yes","kind":"allow_once"}]}})
        assert not called and client.denied
        assert responses[0]["result"]["outcome"] == {"outcome":"cancelled"}
    asyncio.run(scenario())
