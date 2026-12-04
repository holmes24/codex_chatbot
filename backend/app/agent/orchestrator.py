"""AI orchestrator.

Flow per message:
  1. Resolve language (manual selection or auto-detect).
  2. LLM engine (OpenAI tool calling) if OPENAI_API_KEY is configured, otherwise the rule-based engine.
     Both use the same tool engine; the LLM never sees or decides citizen identity.
  3. Tool results become UI cards; write operations become pending actions requiring confirmation.
  4. Grounded reply: the LLM is instructed to answer only from tool results.
"""
from __future__ import annotations

import json
import logging
import time
from typing import Any

from app.agent import intents
from app.agent.i18n import LANGUAGE_NAMES, SUPPORTED, detect_language, t
from app.core.config import get_settings
from app.core.security import Session
from app.tools.engine import ToolOutput, openai_tool_schemas, run_tool, source

log = logging.getLogger(__name__)

SYSTEM_PROMPT = """You are the West Bengal Citizen Assistant, a personal municipal services assistant for a signed-in citizen.

Rules:
- The citizen is already authenticated by the backend. Never ask for or accept another person's ID, mobile number or House ID; tools automatically use the signed-in citizen.
- For personal information (complaint status, house/profile details) call the matching tool. Never guess personal data.
- If the citizen asks about payments, collection status/history, notifications, editing/reopening complaints, bulk waste or house registration, call not_available - those services are not connected yet.
- For general how-to / policy questions call search_knowledge and answer ONLY from the returned passages. If nothing relevant is returned, say you could not find it in the approved documents. Never invent municipal policies, fees, timelines or phone numbers.
- Actions (complaints, edits, reopen, toilet feedback, blood donor registration, blood requests, city ideas) are done ONLY by calling the matching prepare_* tool, which shows the citizen a form with a Confirm button. Never say an action was submitted; say the draft is ready for review and confirmation.
- If a tool reports a service is unavailable or awaiting department confirmation, say so honestly and briefly.
- The UI shows tool results as cards, so keep replies short (1-4 sentences), friendly and specific; mention key numbers/IDs.
- Reply in {language}. Keep names, IDs, complaint numbers, amounts and phone numbers exactly as given.
{demo_note}
Citizen first name: {first_name}. Today: {today}."""


def _first_name(name: str) -> str:
    return (name or "Citizen").split(" ")[0]


def _history_for_llm(conv: list[dict], limit: int = 12) -> list[dict]:
    msgs = []
    for m in conv[-limit:]:
        if m["role"] in ("user", "assistant") and m.get("content"):
            msgs.append({"role": m["role"], "content": m["content"][:2000]})
    return msgs


def _merge(outputs: list[ToolOutput]) -> dict[str, Any]:
    cards, actions, sources = [], [], []
    for o in outputs:
        cards += o.cards
        actions += o.actions
        sources += o.sources
    return {"cards": cards, "actions": actions, "sources": sources}


async def _rules_engine(s: Session, message: str, lang: str) -> tuple[str, str, list[ToolOutput], str]:
    intent = intents.classify(message)
    tool = intents.tool_for(intent, message)
    if not tool:
        return t("unknown", lang), "UNKNOWN", [], "success"
    args = intents.extract_args(intent, message)
    out = await run_tool(tool, s, args, lang, intent_hint=intent)
    final_intent = out.intent or intent
    if out.status == "no_answer" and intent == "GENERAL_INFORMATION":
        final_intent = "UNKNOWN"
    return out.text, final_intent, [out], out.status


async def _llm_engine(s: Session, conv: list[dict], lang: str) -> tuple[str, str, list[ToolOutput], str]:
    from openai import AsyncOpenAI

    settings = get_settings()
    client = AsyncOpenAI(api_key=settings.openai_api_key, timeout=45.0)
    demo_note = "TEST MODE: department APIs are served by a local mock with sample data; if asked, say so." if source() == "mock" else ""
    system = SYSTEM_PROMPT.format(language=LANGUAGE_NAMES[lang], demo_note=demo_note,
                                  first_name=_first_name(s.citizen.name), today=time.strftime("%Y-%m-%d"))
    messages: list[dict] = [{"role": "system", "content": system}] + _history_for_llm(conv)
    outputs: list[ToolOutput] = []
    tools = openai_tool_schemas()
    for _ in range(4):
        resp = await client.chat.completions.create(model=settings.openai_model, messages=messages, tools=tools,
                                                    tool_choice="auto", temperature=0.2)
        msg = resp.choices[0].message
        if not msg.tool_calls:
            intent = next((intents.TOOL_INTENT.get(o.intent, o.intent) for o in outputs), "UNKNOWN")
            status = next((o.status for o in outputs if o.status != "success"), "success")
            return (msg.content or "").strip(), intent, outputs, status
        messages.append({"role": "assistant", "content": msg.content or "",
                         "tool_calls": [tc.model_dump() for tc in msg.tool_calls]})
        for tc in msg.tool_calls:
            try:
                args = json.loads(tc.function.arguments or "{}")
            except json.JSONDecodeError:
                args = {}
            name = tc.function.name
            if name not in intents.TOOL_INTENT:
                payload = {"error": f"unknown tool {name}"}
            else:
                out = await run_tool(name, s, args, lang, intent_hint=intents.TOOL_INTENT.get(name))
                outputs.append(out)
                payload = {"status": out.status, "data": out.data}
            messages.append({"role": "tool", "tool_call_id": tc.id, "content": json.dumps(payload, default=str, ensure_ascii=False)[:8000]})
    return t("unknown", lang), "UNKNOWN", outputs, "error"


async def handle_message(s: Session, conversation_id: str, message: str, language: str = "auto") -> dict:
    lang = language if language in SUPPORTED else detect_language(message)
    conv = s.conversations.setdefault(conversation_id, [])
    conv.append({"role": "user", "content": message, "ts": time.time()})

    engine = "rules"
    if get_settings().llm_enabled:
        try:
            text, intent, outputs, status = await _llm_engine(s, conv, lang)
            engine = "openai"
        except Exception as exc:  # error recovery: degrade to deterministic routing
            log.warning("LLM engine failed, falling back to rules: %s", exc)
            text, intent, outputs, status = await _rules_engine(s, message, lang)
    else:
        text, intent, outputs, status = await _rules_engine(s, message, lang)

    merged = _merge(outputs)
    response = {
        "session_id": conversation_id,
        "message": text,
        "intent": intent,
        "language": lang,
        "cards": merged["cards"],
        "actions": merged["actions"],
        "requires_confirmation": bool(merged["actions"]),
        "sources": merged["sources"],
        "status": "pending_confirmation" if merged["actions"] else status,
        "engine": engine,
        "source": source(),
    }
    conv.append({"role": "assistant", "content": text, "ts": time.time(), "intent": intent,
                 "cards": merged["cards"], "sources": merged["sources"], "actions": merged["actions"]})
    return response
