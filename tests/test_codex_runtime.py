"""Codex-only compatibility and local subprocess diagnostics; no paid calls."""
import asyncio
import json
import os
from pathlib import Path
import subprocess
import sys

import pytest

from connector.adapters import AdapterError, CodexAdapter, CodexFilesAdapter
from connector.codex_runtime import redact
from connector import providers


def fake_cli(tmp_path, mode="success"):
    script = tmp_path / "fake_codex.py"
    script.write_text("MODE=" + repr(mode) + "\n" + r'''
import json, os, sys
from pathlib import Path
if '--ignore-user-config' in sys.argv or '--no-subagents' in sys.argv:
    print("error: unexpected argument '--ignore-user-config' found", file=sys.stderr)
    sys.exit(2)
if '--help' in sys.argv:
    print('--json --sandbox --ephemeral --output-schema')
    sys.exit()
if '--version' in sys.argv:
    print('codex-cli fixture')
    sys.exit()
assert sys.argv[1:3] == ['-a','never']
assert '--sandbox' in sys.argv and '--ephemeral' in sys.argv
assert '--dangerously-bypass-approvals-and-sandbox' not in sys.argv
assert not any(key.startswith('AGENTMESH_') for key in os.environ)
assert os.environ.get('CODEX_HOME') == str(Path.cwd() / 'authorized-codex-home')
prompt=sys.stdin.read()
Path('prompt-count').write_text('1')
if MODE in ('timeout','cancel'):
    import time
    time.sleep(60)
def send(event):print(json.dumps(event),flush=True)
if MODE == 'stderr':
    print('Windows sandbox setup denied; API_KEY=secret-fixture-api-value Bearer fixture-bearer-value https://example.test/auth?token=private-url',file=sys.stderr)
    sys.exit(2)
if MODE == 'failed':
    send({'type':'turn.failed','error':{'message':'Quota exceeded; access_token=private-token'}})
    sys.exit(1)
if MODE == 'malformed':
    text='not a structured file proposal'
elif MODE == 'blocked':
    text='AGENTMESH_BLOCKED Windows workspace approval denied. Authorize the task worktree locally.'
elif '--output-schema' in sys.argv:
    text=json.dumps({'summary':'Ready','blocked':False,'files':[{'path':'probe.py','content':'value = 5\n'}]})
else:
    text='Ready'
if MODE == 'recovered':
    send({'type':'error','message':'Connection lost; reconnecting'})
send({'type':'item.completed','item':{'type':'agent_message','text':text}})
if MODE != 'incomplete':
    send({'type':'turn.completed','usage':{'input_tokens':5,'output_tokens':3}})
if MODE == 'nonzero':
    sys.exit(7)
''', encoding="utf-8")
    return (sys.executable, str(script))


@pytest.fixture
def local(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("CODEX_HOME", str(tmp_path / "authorized-codex-home"))
    monkeypatch.setenv("AGENTMESH_PROJECT_KEY", "private-agentmesh-fixture-key")
    monkeypatch.setenv("OPENAI_API_KEY", "secret-fixture-api-value")
    return tmp_path


def test_portable_arguments_reproduce_old_rejection_and_fix(local):
    command = fake_cli(local)
    old = subprocess.run([*command, '-a','never','exec','--json','--sandbox','workspace-write',
                          '--ignore-user-config','--no-subagents','--ephemeral','-'],
                         input=b'',capture_output=True)
    assert old.returncode == 2 and b"unexpected argument" in old.stderr
    result = asyncio.run(CodexAdapter(command).run("Fixture task", local))
    assert result.summary == "Ready" and result.input_tokens == 5


def test_recovered_error_does_not_poison_completed_turn(local):
    result = asyncio.run(CodexAdapter(fake_cli(local, "recovered")).run("Fixture task", local))
    assert result.summary == "Ready"
    assert not list((local / ".agentmesh").glob("diagnostics/*"))


@pytest.mark.parametrize("mode,reason,detail", [
    ("stderr","provider_error","Windows sandbox setup denied"),
    ("failed","quota","Quota exceeded"),
    ("incomplete","provider_error","No completed Codex turn"),
    ("nonzero","provider_error","Codex exited with status 7"),
    ("blocked","provider_error","workspace approval denied")])
def test_actual_failure_logged_without_credentials(local, mode, reason, detail):
    with pytest.raises(AdapterError) as caught:
        asyncio.run(CodexAdapter(fake_cli(local, mode)).run("Fixture task", local))
    assert caught.value.reason == reason
    assert detail in str(caught.value)
    files = list((local / ".agentmesh" / "diagnostics").glob("codex-*.json"))
    assert len(files) == 1
    record = files[0].read_text(encoding="utf-8")
    for private in ["secret-fixture-api-value", "fixture-bearer-value", "private-url", "private-token", "Fixture task"]:
        assert private not in record and private not in str(caught.value)
    assert json.loads(record)["provider"] == "codex"


def test_structured_file_output_and_invalid_output(local):
    result = asyncio.run(CodexFilesAdapter(fake_cli(local)).run("Fixture task", local))
    assert result.summary == "Ready" and (local / "probe.py").read_text() == "value = 5\n"
    with pytest.raises(AdapterError, match="Invalid file proposal"):
        asyncio.run(CodexFilesAdapter(fake_cli(local, "malformed")).run("Fixture task", local))
    assert list((local / ".agentmesh" / "diagnostics").glob("codex-*.json"))


def test_schema_response_not_silently_truncated():
    adapter = CodexAdapter("fixture", schema=Path("schema.json"))
    text = json.dumps({"summary":"Ready","blocked":False,"files":[{"path":"f.py","content":"\u2603"*20000}]})
    assert len(text) > 100000
    state = {}
    adapter.consume({"type":"item.completed","item":{"type":"agent_message","text":text}},state)
    assert state["summary"] == text
    from connector.changes import FileProposal
    assert FileProposal.model_validate_json(state["summary"]).files[0].content == "\u2603" * 20000


@pytest.mark.skipif(os.name != "nt", reason="Windows npm layout")
@pytest.mark.parametrize("layout", ["hoisted", "nested", "node"])
def test_windows_codex_respects_path_and_resolves_npm(local, monkeypatch, layout):
    shim = local / "npm" / "codex.cmd"
    shim.parent.mkdir()
    shim.touch()
    entry = shim.parent / "node_modules" / "@openai" / "codex" / "bin" / "codex.js"
    entry.parent.mkdir(parents=True)
    entry.touch()
    monkeypatch.setattr(providers.platform, "machine", lambda: "AMD64")
    def which(name):
        return {"codex":str(shim), "codex.exe":str(local/"different-codex.exe"), "node.exe":"node.exe"}.get(name)
    monkeypatch.setattr(providers.shutil, "which", which)
    if layout == "node":
        assert providers.resolve_tool("codex") == ("node.exe", str(entry))
    else:
        root = entry.parents[2] if layout == "hoisted" else entry.parents[1]/"node_modules"/"@openai"
        binary = root / "codex-win32-x64" / "vendor" / "x86_64-pc-windows-msvc" / "codex" / "codex.exe"
        binary.parent.mkdir(parents=True)
        binary.touch()
        assert providers.resolve_tool("codex") == (str(binary),)


def test_redactor_handles_prompt_environment_and_url(local):
    value = redact('private-agentmesh-fixture-key secret-fixture-api-value https://user:pass@example.test/?code=private', "irrelevant")
    assert 'fixture-key' not in value and 'fixture-api' not in value and 'user:pass' not in value and 'code=private' not in value
    assert str(Path.home().as_posix()) not in redact(Path.home().as_posix() + '/project')


@pytest.mark.parametrize("mode", ["timeout", "cancel"])
def test_codex_timeout_and_cancellation_clean_up(local, mode):
    async def scenario():
        adapter = CodexAdapter(fake_cli(local, mode), timeout=.3 if mode == "timeout" else 10)
        job = asyncio.create_task(adapter.run("Fixture task", local))
        if mode == "cancel":
            async with asyncio.timeout(5):
                while not (local / "prompt-count").exists():
                    await asyncio.sleep(.02)
            job.cancel()
            with pytest.raises(asyncio.CancelledError):
                await job
        else:
            with pytest.raises(AdapterError, match="timeout"):
                await job
    asyncio.run(scenario())


def test_zero_inference_diagnostic_uses_structured_profile(local, monkeypatch, capsys):
    from connector import codex_diagnostics
    profile = local / "device.json"
    profile.write_text(json.dumps({"device_id":"11111111-1111-4111-8111-111111111111", "name":"PC",
        "agents":[{"id":"22222222-2222-4222-8222-222222222222", "name":"Backend", "provider":"Codex",
                   "capabilities":["backend"],"mode":"codex","execution":"propose_files","budget":5}]}),encoding="utf-8")
    command = fake_cli(local)
    monkeypatch.setattr(codex_diagnostics, "resolve_tool", lambda name: command)
    asyncio.run(codex_diagnostics.check(config=profile))
    output = capsys.readouterr().out
    assert "propose_files" in output and "read-only" in output and "--output-schema" in output
    assert not (local / "prompt-count").exists()


def test_completed_turn_never_clears_terminal_failure():
    adapter = CodexAdapter("fixture")
    state = {}
    adapter.consume({"type":"turn.failed","error":{"message":"Final failure"}}, state)
    adapter.consume({"type":"turn.completed","usage":{}}, state)
    assert state["failure"] == "Final failure" and state["terminal_failure"]
