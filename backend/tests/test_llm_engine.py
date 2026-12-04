"""Exercises the OpenAI tool-calling loop with a fake client (no network, no key needed)."""
import asyncio
import json
from types import SimpleNamespace

import openai

from app.agent import orchestrator
from app.core.config import get_settings
from app.core.security import CitizenContext, Session


class _ToolCall:
    def __init__(self, name, args):
        self.id = f"call_{name}"
        self.function = SimpleNamespace(name=name, arguments=json.dumps(args))

    def model_dump(self):
        return {"id": self.id, "type": "function", "function": {"name": self.function.name, "arguments": self.function.arguments}}


class FakeClient:
    def __init__(self, script):
        self.script = list(script)
        self.seen = []
        self.chat = SimpleNamespace(completions=SimpleNamespace(create=self._create))

    async def _create(self, **kw):
        self.seen.append(kw["messages"])
        tool_calls, content = self.script.pop(0)
        msg = SimpleNamespace(content=content, tool_calls=tool_calls)
        return SimpleNamespace(choices=[SimpleNamespace(message=msg)])


def _session():
    return Session(token="t", citizen=CitizenContext(5, "Test Citizen", "9000000005", "", "w", "HSE-TEST-0005", "Block G Venkatesh Nagar"))


def test_llm_tool_loop(monkeypatch):
    fake = FakeClient([
        ([_ToolCall("find_toilets", {})], ""),
        (None, "There is one public toilet: Bengal Sbm."),
    ])
    monkeypatch.setattr(openai, "AsyncOpenAI", lambda **kw: fake)
    monkeypatch.setattr(get_settings(), "openai_api_key", "sk-test")
    try:
        r = asyncio.run(orchestrator.handle_message(_session(), "c1", "any public toilet nearby?", "auto"))
    finally:
        monkeypatch.setattr(get_settings(), "openai_api_key", "")
    assert r["engine"] == "openai"
    assert r["intent"] == "TOILET_LOCATOR"
    assert r["cards"][0]["type"] == "toilets"
    tool_msg = fake.seen[1][-1]
    assert tool_msg["role"] == "tool" and "Bengal Sbm" in tool_msg["content"]


def test_llm_action_requires_confirmation(monkeypatch):
    fake = FakeClient([
        ([_ToolCall("prepare_grievance", {"issue_hint": "drain is choked", "description": "Drain near my house is choked"})], ""),
        (None, "I've prepared the complaint draft for you to review and confirm."),
    ])
    monkeypatch.setattr(openai, "AsyncOpenAI", lambda **kw: fake)
    monkeypatch.setattr(get_settings(), "openai_api_key", "sk-test")
    try:
        r = asyncio.run(orchestrator.handle_message(_session(), "c2", "drain is choked near my house", "en"))
    finally:
        monkeypatch.setattr(get_settings(), "openai_api_key", "")
    assert r["requires_confirmation"] and r["status"] == "pending_confirmation"
    assert r["actions"][0]["fields"]["issue_id"] == 301


def test_llm_failure_falls_back_to_rules(monkeypatch):
    def boom(**kw):
        raise RuntimeError("network down")
    monkeypatch.setattr(openai, "AsyncOpenAI", boom)
    monkeypatch.setattr(get_settings(), "openai_api_key", "sk-test")
    try:
        r = asyncio.run(orchestrator.handle_message(_session(), "c3", "Where is my garbage van?", "en"))
    finally:
        monkeypatch.setattr(get_settings(), "openai_api_key", "")
    assert r["engine"] == "rules" and r["intent"] == "GARBAGE_VAN_TRACKING"
