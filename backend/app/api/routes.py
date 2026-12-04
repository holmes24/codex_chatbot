from __future__ import annotations

import secrets
import time
from typing import Any, Literal

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile
from pydantic import BaseModel, Field

from app.agent.actions import execute_action
from app.agent.i18n import SUPPORTED, detect_language
from app.agent.orchestrator import handle_message
from app.core.config import get_settings
from app.core.security import CitizenContext, Session, chat_rate_limited, require_session, sessions, validate_image
from app.integrations.department import DepartmentAPIError, RewardAPI
from app.rag.pipeline import get_kb
from app.services.capabilities import API_KEY_NOTE, NOT_PROVIDED, capability_matrix
from app.tools.engine import run_tool, source

router = APIRouter(prefix="/api/v1")


class SessionRequest(BaseModel):
    citizen_id: int = Field(gt=0, description="Logged-in citizen's id in the Citizen App (used for GetCitizenById / userId)")
    wallet_id: str = Field(default="", max_length=64, description="Citizen's walletId (needed for toilet feedback and donor registration)")


class ChatRequest(BaseModel):
    session_id: str = Field(default="", max_length=64, description="Conversation id; created if empty")
    message: str = Field(min_length=1, max_length=2000)
    language: Literal["auto", "en", "bn", "hi"] = "auto"


class ConfirmRequest(BaseModel):
    session_id: str = Field(max_length=64)
    action_id: str = Field(max_length=32)
    decision: Literal["confirm", "cancel"]
    fields: dict[str, Any] = Field(default_factory=dict)
    language: Literal["auto", "en", "bn", "hi"] = "en"


class StartActionRequest(BaseModel):
    type: Literal["grievance_submit", "toilet_feedback", "blood_donor_registration", "blood_request", "city_idea"]
    args: dict[str, Any] = Field(default_factory=dict)
    session_id: str = Field(default="", max_length=64)
    language: Literal["en", "bn", "hi"] = "en"


@router.get("/services")
async def services() -> dict:
    s = get_settings()
    return {"department_api_mode": "mock" if s.is_mock else "live", "llm": "openai" if s.llm_enabled else "rules",
            "endpoints": capability_matrix(), "not_connected": list(NOT_PROVIDED.values()),
            "notes": [API_KEY_NOTE] if not (s.reward_api_key and s.grievance_api_key) else []}


@router.post("/auth/session")
async def start_session(req: SessionRequest) -> dict:
    """Starts a chatbot session for the citizen logged in to the Citizen App.

    The citizen profile is loaded server-side from GetCitizenById; mobile, House ID etc. are never taken from the client.
    PRODUCTION NOTE: the documented APIs contain no token-verification endpoint, so the Android app's login token
    must be verified here before go-live (see docs/ANDROID_INTEGRATION.md).
    """
    try:
        body = await RewardAPI().get_citizen_by_id(req.citizen_id)
    except DepartmentAPIError as e:
        raise HTTPException(502 if e.status_code != 404 else 404, f"Could not load citizen details: {e}")
    c = body.get("citizen") or {}
    if not c:
        raise HTTPException(404, "Citizen not found")
    ctx = CitizenContext(citizen_id=req.citizen_id, name=c.get("name") or "", mobile=c.get("mobile") or "", email=c.get("email") or "",
                         wallet_id=req.wallet_id, house_id=c.get("houseId") or "", address=c.get("address") or "",
                         ward_name=c.get("wardName") or "", zone_name=c.get("zoneName") or "")
    session = sessions.create(ctx)
    return {"token": session.token, "source": source(), "citizen": {"name": ctx.name, "house_id": ctx.house_id}}


@router.post("/auth/logout")
async def logout(session: Session = Depends(require_session)) -> dict:
    sessions.delete(session.token)
    return {"ok": True}


@router.post("/chat")
async def chat(req: ChatRequest, session: Session = Depends(chat_rate_limited)) -> dict:
    return await handle_message(session, req.session_id or secrets.token_hex(8), req.message.strip(), req.language)


@router.post("/chat/confirm")
async def confirm(req: ConfirmRequest, session: Session = Depends(chat_rate_limited)) -> dict:
    lang = req.language if req.language in SUPPORTED else "en"
    return await execute_action(session, req.session_id, req.action_id, req.decision, req.fields, lang)


@router.post("/chat/upload")
async def upload(file: UploadFile = File(...), session: Session = Depends(chat_rate_limited)) -> dict:
    data = await file.read(int(get_settings().max_upload_mb * 1024 * 1024) + 1)
    ctype = validate_image(data, file.content_type)
    if len(session.uploads) >= 10:
        session.uploads.pop(next(iter(session.uploads)))
    upload_id = secrets.token_hex(8)
    session.uploads[upload_id] = {"filename": f"img_{int(time.time() * 1000)}.{'jpg' if ctype == 'image/jpeg' else 'png'}",
                                  "content_type": ctype, "data": data}
    return {"upload_id": upload_id, "size": len(data), "content_type": ctype}


@router.post("/chat/action")
async def start_action(req: StartActionRequest, session: Session = Depends(chat_rate_limited)) -> dict:
    """Opens a draft form directly (e.g. 'Request' button on a donor card)."""
    tool = {"grievance_submit": "prepare_grievance", "toilet_feedback": "prepare_toilet_feedback",
            "blood_donor_registration": "prepare_blood_donor_registration", "blood_request": "prepare_blood_request",
            "city_idea": "prepare_city_idea"}[req.type]
    out = await run_tool(tool, session, req.args, req.language)
    return {"session_id": req.session_id or secrets.token_hex(8), "message": out.text, "intent": out.intent, "cards": out.cards,
            "actions": out.actions, "sources": [], "requires_confirmation": bool(out.actions), "status": out.status, "source": source()}


@router.get("/chat/history")
async def history(session_id: str | None = Query(default=None, max_length=64), session: Session = Depends(require_session)) -> dict:
    if session_id:
        return {"session_id": session_id, "messages": session.conversations.get(session_id, [])}
    convs = []
    for cid, msgs in session.conversations.items():
        first = next((m["content"] for m in msgs if m["role"] == "user"), "New conversation")
        convs.append({"session_id": cid, "title": first[:60], "updated_at": msgs[-1]["ts"] if msgs else 0, "messages": len(msgs)})
    return {"conversations": sorted(convs, key=lambda c: c["updated_at"], reverse=True)}


@router.get("/rag/search")
async def rag_search(q: str = Query(min_length=2, max_length=500), top_k: int = Query(5, ge=1, le=10)) -> dict:
    lang = detect_language(q)
    kb = get_kb()
    return {"query": q, "language": lang, "embedder": kb.embedder.name, "results": kb.search(q, top_k=top_k, language=lang)}


@router.post("/documents/ingest")
async def ingest(session: Session = Depends(require_session)) -> dict:
    return get_kb().ingest_directory()
