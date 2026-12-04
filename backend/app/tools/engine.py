"""Chatbot tools. Every tool maps to the documented department endpoints (see services/capabilities.py).

* Citizen identity (id, mobile, house, wallet) comes ONLY from the server-side session.
* Read tools call the API and return data for the LLM plus UI cards.
* Write tools never submit: they create a pending action that the citizen must confirm
  (executed in agent/actions.py).
"""
from __future__ import annotations

import logging
import re
import secrets
import time
from dataclasses import dataclass, field
from typing import Any, Awaitable, Callable

from app.agent.i18n import t
from app.core.config import get_settings
from app.core.security import Session
from app.integrations.department import DepartmentAPIError, GrievanceAPI, RewardAPI
from app.rag.pipeline import get_kb, tokenize
from app.services.capabilities import CAPABILITIES, NOT_PROVIDED

log = logging.getLogger(__name__)


@dataclass
class ToolOutput:
    intent: str
    data: Any = None
    cards: list[dict] = field(default_factory=list)
    text: str = ""
    actions: list[dict] = field(default_factory=list)
    sources: list[dict] = field(default_factory=list)
    status: str = "success"


def source() -> str:
    return "mock" if get_settings().is_mock else "live"


def _card(kind: str, data: Any, **extra) -> dict:
    return {"type": kind, "data": data, "source": source(), **extra}


def mask_mobile(m: str | None) -> str:
    m = re.sub(r"\D", "", m or "")
    return f"{m[:2]}******{m[-2:]}" if len(m) >= 6 else ""


def new_action(s: Session, kind: str, title: str, fields: dict, options: dict | None = None) -> dict:
    action = {"action_id": secrets.token_hex(8), "type": kind, "status": "pending", "title": title,
              "fields": fields, "options": options or {}, "created_at": time.time(), "source": source()}
    s.actions[action["action_id"]] = action
    return action


# ---------------------------------------------------------------- master data (cached 10 min)
_cache: dict[str, tuple[float, Any]] = {}


async def _cached(key: str, loader: Callable[[], Awaitable[Any]]) -> Any:
    hit = _cache.get(key)
    if hit and time.time() - hit[0] < 600:
        return hit[1]
    value = await loader()
    _cache[key] = (time.time(), value)
    return value


async def grievance_types() -> list[dict]:
    return await _cached("types", lambda: _field(GrievanceAPI().get_grievance_type_list(), "grievanceTypeList"))


async def districts() -> list[dict]:
    return await _cached("districts", lambda: _field(GrievanceAPI().get_district_list(), "districtList"))


async def zones() -> list[dict]:
    async def load():
        body = await GrievanceAPI().get_zone_list()
        if isinstance(body, list):
            return body
        return next((body[k] for k in ("zoneList", "data") if isinstance(body.get(k), list)), [])
    return await _cached("zones", load)


async def _field(coro, key: str):
    return (await coro).get(key) or []


# ---------------------------------------------------------------- issue matching
ISSUE_SYNONYMS: list[tuple[str, str]] = [
    (r"(multiple|several|many|two|three|four|five|\d+)\s+days|for days|কয়েক দিন|তিন দিন|দিন ধরে|कई दिन|तीन दिन|दिनों से", "Missed collection for multiple days"),
    (r"not (been )?collected|hasn'?t been collected|no pickup|not picked|সংগ্রহ (করা )?হয়নি|নেয়নি|नहीं उठा|नहीं उठाया", "Waste not collected"),
    (r"irregular collection|comes? (late|irregular)|অনিয়মিত", "Irregular collection"),
    (r"partial", "Partial collection"),
    (r"did ?n[o']t (visit|come)|never came|not visit|আসেনি|नहीं आया", "Collector did not visit lane/house"),
    (r"not (been )?(cleaned|swept)|sweep", "Street not cleaned"),
    (r"litter", "Litter accumulation"),
    (r"choked|clogged|blocked drain|drain.*block|নর্দমা|नाली", "Drain is choked / Sewer is clogged"),
    (r"overflow", "Water is overflowing from the drain"),
    (r"smell|stink|দুর্গন্ধ|बदबू", "Foul smell due to drain water"),
    (r"construction|debris|demolition", "Construction & demolition waste not lifted"),
    (r"garden|horticulture", "Garden / horticulture waste not collected"),
    (r"dead animal", "Dead animal lifting issue"),
    (r"misbehav|rude|abusive", "Misbehavior by staff"),
    (r"\btips?\b|bribe", "Demand for tips"),
    (r"dump", "Open dumping"),
    (r"burn", "Burning of waste"),
]


def match_issue(text: str, types: list[dict]) -> tuple[dict, dict] | None:
    """Match free text to an issue from the live GetGrievanceTypeListNew response (by issue name)."""
    low = text.lower()
    index = {i.get("issueNameEn", "").lower(): (i, c) for c in types for i in c.get("issues", [])}
    for pattern, name in ISSUE_SYNONYMS:
        if re.search(pattern, low) and name.lower() in index:
            return index[name.lower()]
    best, best_score = None, 0
    words = set(tokenize(low))
    for name, pair in index.items():
        score = len(words & set(tokenize(name)))
        if score > best_score:
            best, best_score = pair, score
    return best if best_score >= 2 else None


# ---------------------------------------------------------------- read tools
async def get_my_profile(s: Session, a: dict, lang: str) -> ToolOutput:
    body = await RewardAPI().get_citizen_by_id(s.citizen.citizen_id)
    p = dict(body.get("citizen") or {})
    p["mobile"] = mask_mobile(p.get("mobile"))
    return ToolOutput("HOUSE_DETAILS", p, [_card("profile", p)], t("profile", lang))


async def check_my_grievances(s: Session, a: dict, lang: str) -> ToolOutput:
    body = await GrievanceAPI().check_grievance_status_by_mobile(s.citizen.mobile)
    # Response structure is not documented: find the first list of records, otherwise show the body as returned.
    records = body if isinstance(body, list) else next((v for v in body.values() if isinstance(v, list)), None) if isinstance(body, dict) else None
    if records is not None:
        no = (a.get("complaint_no") or "").strip().casefold()
        status = (a.get("status") or "").strip().casefold()
        records = [r for r in records if isinstance(r, dict)
                   and (not (r.get("monileNo") or r.get("mobileNo"))
                        or str(r.get("monileNo") or r.get("mobileNo")).strip() == s.citizen.mobile.strip())
                   and (not no or str(r.get("complaintNo", "")).strip().casefold() == no)]
        if status and status != "open":
            records = [r for r in records if str(r.get("status", "")).strip().casefold() == status]
        if not records:
            return ToolOutput("CHECK_MY_COMPLAINTS", {"records": []}, [], t("complaints_none", lang))
    data = {"records": records} if records is not None else {"response": body}
    card = _card("records", {"title": "Your complaints", "records": records, "raw": None if records is not None else body,
                             "note": "Response format of checkGrievanceStatusByMobileNo is not documented; fields are shown as returned."})
    text = t("complaints_found", lang, n=len(records)) if records else t("complaints_raw", lang)
    return ToolOutput("CHECK_MY_COMPLAINTS", data, [card], text)


async def track_garbage_vehicle(s: Session, a: dict, lang: str) -> ToolOutput:
    body = await RewardAPI().get_all_current_user()
    rows = body.get("data") or []
    if not rows:
        return ToolOutput("GARBAGE_VAN_TRACKING", {"data": []}, [], t("vehicle_none", lang), status="no_data")
    card = _card("records", {"title": "Garbage vehicle tracking", "records": rows,
                             "note": "Tracking data structure is pending confirmation; fields are shown as returned."})
    return ToolOutput("GARBAGE_VAN_TRACKING", {"data": rows}, [card], t("vehicle_raw", lang))


async def find_toilets(s: Session, a: dict, lang: str) -> ToolOutput:
    rows = (await RewardAPI().get_toilet_location_details()).get("toiletLocDetails") or []
    q = (a.get("query") or "").strip().lower()
    if q:
        rows = [r for r in rows if q in f"{r.get('toiletName', '')} {r.get('toiletAddress', '')}".lower()] or rows
    if not rows:
        return ToolOutput("TOILET_LOCATOR", [], [], t("toilets_none", lang), status="no_data")
    return ToolOutput("TOILET_LOCATOR", rows, [_card("toilets", rows)], t("toilets", lang, count=len(rows)))


BLOOD_GROUPS = ["A+", "A-", "B+", "B-", "AB+", "AB-", "O+", "O-"]


def normalize_blood_group(text: str | None) -> str | None:
    if not text:
        return None
    m = re.search(r"\b(ab|a|b|o)\s*(\+|-|positive|negative|pos|neg|\+ve|-ve)", text.lower())
    if not m:
        return None
    return m.group(1).upper() + ("+" if m.group(2) in ("+", "positive", "pos", "+ve") else "-")


def _public_donor(d: dict) -> dict:
    """The app shows only name, age, gender and blood group. Contact details are never sent to the UI or LLM."""
    donor = {k: d.get(k) for k in ("bdR_Id", "bD_Name", "bD_Age", "bD_Gender", "bD_BGType", "bD_District")}
    donor["bD_BGType"] = normalize_blood_group(donor["bD_BGType"]) or donor["bD_BGType"]
    return donor


async def _donors(group: str | None) -> list[dict]:
    rows = [_public_donor(d) for d in (await RewardAPI().get_blood_donor_details()).get("bloodDonorDetails") or []]
    return [r for r in rows if r["bD_BGType"] == group] if group in BLOOD_GROUPS else rows


async def search_blood_donors(s: Session, a: dict, lang: str) -> ToolOutput:
    group = normalize_blood_group(a.get("blood_group")) or a.get("blood_group")
    rows = await _donors(group)
    return ToolOutput("BLOOD_DONOR_SEARCH", rows, [_card("donors", rows)],
                      t("donors", lang, count=len(rows), group=f" ({group})" if group in BLOOD_GROUPS else ""))


async def get_city_info(s: Session, a: dict, lang: str) -> ToolOutput:
    rows = (await RewardAPI().get_city_info()).get("cityInfoDetails") or []
    topic = (a.get("topic") or "").lower()
    if topic:
        rows = [r for r in rows if topic in f"{r.get('cityAttraction', '')} {r.get('title', '')}".lower()] or rows
    plain = [{"title": r.get("title"), "category": r.get("cityAttraction"),
              "text": re.sub(r"<[^>]+>", " ", r.get("cityinfo") or "").strip()[:800]} for r in rows]
    return ToolOutput("CITY_INFORMATION", plain, [_card("city_info", rows)], t("city_info", lang))


async def get_how_to_reach(s: Session, a: dict, lang: str) -> ToolOutput:
    d = (await RewardAPI().get_how_to_reach()).get("howToReachData") or {}
    return ToolOutput("CITY_INFORMATION", d, [_card("how_to_reach", d)], t("how_to_reach", lang))


async def search_knowledge(s: Session, a: dict, lang: str) -> ToolOutput:
    hits = get_kb().search(a.get("query") or "", category=a.get("category"), language=lang)
    intent = a.get("_intent") or "GENERAL_INFORMATION"
    if not hits:
        return ToolOutput(intent, {"results": [], "note": "No relevant approved document found."}, [], t("rag_none", lang), status="no_answer")
    sources = [{"title": h["title"], "section": h["section"], "source": h["source"], "document_id": h["document_id"],
                "page_number": h["page_number"], "score": h["score"]} for h in hits]
    best = hits[0]["text"].split("\n", 1)[-1]
    data = {"results": [{"title": h["title"], "section": h["section"], "text": h["text"]} for h in hits]}
    return ToolOutput(intent, data, [], f"{t('rag_answer', lang)}\n\n{best}", sources=sources)


async def not_available(s: Session, a: dict, lang: str) -> ToolOutput:
    topic = NOT_PROVIDED.get(a.get("topic", ""), "this service")
    return ToolOutput(a.get("_intent") or "UNKNOWN", {"available": False, "topic": topic}, [], t("not_provided", lang, topic=topic), status="unavailable")


# ---------------------------------------------------------------- action tools (create drafts only)
async def prepare_grievance(s: Session, a: dict, lang: str) -> ToolOutput:
    types, dists, zs = await grievance_types(), await districts(), await zones()
    issue = None
    if a.get("issue_id"):
        issue = next(((i, c) for c in types for i in c.get("issues", []) if str(i["issueId"]) == str(a["issue_id"])), None)
    if not issue:
        issue = match_issue(" ".join(str(a.get(k) or "") for k in ("issue_hint", "description")), types)
    c = s.citizen
    zone = next((z for z in zs if z.get("zoneName") and z.get("zoneName") == c.zone_name), None)
    fields = {
        "issue_id": issue[0]["issueId"] if issue else None,
        "description": (a.get("description") or "").strip()[:1000],
        "address": (a.get("address") or c.address or "").strip(),
        "landmark": (a.get("landmark") or "").strip(),
        "pincode": "",
        "district_id": dists[0]["disid"] if len(dists) == 1 else None,
        "zone_id": zone.get("zoneId") if zone else None,
        "photo_upload_id": None,
    }
    action = new_action(s, "grievance_submit", "Register cleanliness complaint", fields, {
        "grievance_types": types, "districts": dists, "zones": zs,
        "citizen": {"name": c.name, "mobile": mask_mobile(c.mobile), "houseId": c.house_id},
    })
    issue_txt = f" ({issue[1]['categoryNameEn']} - {issue[0]['issueNameEn']})" if issue else ""
    return ToolOutput("REGISTER_GRIEVANCE", {"draft_created": True, "prefilled": fields,
                                             "note": "The citizen must review, attach a photo and press Confirm."},
                      [_card("action", action)], t("grievance_draft", lang, issue=issue_txt), actions=[action], status="pending_confirmation")


async def prepare_toilet_feedback(s: Session, a: dict, lang: str) -> ToolOutput:
    rows = (await RewardAPI().get_toilet_location_details()).get("toiletLocDetails") or []
    rating = (a.get("rating") or "").capitalize()
    fields = {"toilet_id": a.get("toilet_id") or (rows[0]["toiletId"] if len(rows) == 1 else None),
              "rating": rating if rating in ("Good", "Average", "Moderate", "Poor") else None}
    action = new_action(s, "toilet_feedback", "Toilet feedback", fields, {"toilets": rows, "ratings": ["Good", "Average", "Moderate", "Poor"]})
    return ToolOutput("TOILET_FEEDBACK", {"draft_created": True}, [_card("action", action)], t("toilet_feedback_form", lang),
                      actions=[action], status="pending_confirmation")


async def prepare_blood_donor_registration(s: Session, a: dict, lang: str) -> ToolOutput:
    c = s.citizen
    fields = {"name": c.name, "age": None, "gender": "", "mobile": c.mobile, "email": c.email, "address": c.address,
              "blood_group": normalize_blood_group(a.get("blood_group")), "last_donation_date": ""}
    action = new_action(s, "blood_donor_registration", "Blood donor registration", fields,
                        {"blood_groups": BLOOD_GROUPS, "genders": ["Male", "Female", "Other"]})
    return ToolOutput("BLOOD_DONOR_REGISTRATION", {"draft_created": True}, [_card("action", action)], t("donor_form", lang),
                      actions=[action], status="pending_confirmation")


async def prepare_blood_request(s: Session, a: dict, lang: str) -> ToolOutput:
    group = normalize_blood_group(a.get("blood_group")) or a.get("blood_group")
    rows = await _donors(group)
    fields = {"donor_id": a.get("donor_id") or (rows[0]["bdR_Id"] if len(rows) == 1 else None)}
    action = new_action(s, "blood_request", "Send blood request", fields, {"donors": rows})
    return ToolOutput("BLOOD_REQUEST", {"draft_created": True, "matching_donors": len(rows)}, [_card("action", action)],
                      t("blood_request", lang), actions=[action], status="pending_confirmation")


async def prepare_city_idea(s: Session, a: dict, lang: str) -> ToolOutput:
    cats = ["Citizen Feedback", "About Services Related Improvement", "New Innovative Ideas"]
    fields = {"category": a.get("category") if a.get("category") in cats else None, "remark": a.get("remark") or "",
              "address": s.citizen.address}
    action = new_action(s, "city_idea", "My City My Idea", fields, {"categories": cats})
    return ToolOutput("MY_CITY_IDEA", {"draft_created": True}, [_card("action", action)], t("city_idea_form", lang),
                      actions=[action], status="pending_confirmation")


# ---------------------------------------------------------------- registry
Executor = Callable[[Session, dict, str], Awaitable[ToolOutput]]

TOOLS: dict[str, tuple[Executor, str, dict, str | None]] = {
    "get_my_profile": (get_my_profile, "Get the signed-in citizen's details: name, House ID, address, area, ward, zone, ULB.", {}, "citizen_profile"),
    "check_my_grievances": (check_my_grievances, "Get the status of the signed-in citizen's complaints (looked up by their registered mobile).",
                            {"complaint_no": {"type": "string", "description": "Optional complaint number to focus on"}}, "grievance_status"),
    "prepare_grievance": (prepare_grievance, "Prepare a cleanliness/sanitation complaint DRAFT for the citizen to review, add a photo and confirm. Never submits.",
                          {"issue_hint": {"type": "string"}, "description": {"type": "string"}, "address": {"type": "string"}, "landmark": {"type": "string"}},
                          "grievance_submit"),
    "track_garbage_vehicle": (track_garbage_vehicle, "Get garbage van tracking data.", {}, "vehicle_tracking"),
    "find_toilets": (find_toilets, "Find public toilets, optionally filtered by name/area.", {"query": {"type": "string"}}, "toilet_locator"),
    "prepare_toilet_feedback": (prepare_toilet_feedback, "Prepare toilet feedback (Good/Average/Moderate/Poor) for confirmation.",
                                {"toilet_id": {"type": "integer"}, "rating": {"type": "string", "enum": ["Good", "Average", "Moderate", "Poor"]}}, "toilet_feedback"),
    "search_blood_donors": (search_blood_donors, "List registered blood donors, optionally by blood group (e.g. B+).", {"blood_group": {"type": "string"}}, "blood_donor_list"),
    "prepare_blood_donor_registration": (prepare_blood_donor_registration, "Prepare the blood donor registration form for confirmation.",
                                         {"blood_group": {"type": "string"}}, "blood_donor_registration"),
    "prepare_blood_request": (prepare_blood_request, "Prepare a blood request notification to a registered donor, for confirmation.",
                              {"blood_group": {"type": "string"}, "donor_id": {"type": "integer"}}, "blood_request"),
    "get_city_info": (get_city_info, "Get My City information: City Info, Heritage, Tourism, Culture, Food, Nature.", {"topic": {"type": "string"}}, "city_info"),
    "get_how_to_reach": (get_how_to_reach, "Get how to reach the city by road, train and air.", {}, "how_to_reach"),
    "prepare_city_idea": (prepare_city_idea, "Prepare a My City My Idea suggestion for confirmation.",
                          {"category": {"type": "string", "enum": ["Citizen Feedback", "About Services Related Improvement", "New Innovative Ideas"]},
                           "remark": {"type": "string"}}, "city_idea"),
    "search_knowledge": (search_knowledge, "Search the Citizen App help guides for general how-to questions. Never for personal records.",
                         {"query": {"type": "string"}}, None),
    "not_available": (not_available, "Use when the citizen asks about a service that has no API yet: payments, collection status/history, notifications, editing/reopening complaints, bulk waste, house registration.",
                      {"topic": {"type": "string", "enum": list(NOT_PROVIDED)}}, None),
}


def openai_tool_schemas() -> list[dict]:
    return [{"type": "function", "function": {"name": n, "description": d,
             "parameters": {"type": "object", "properties": p, "additionalProperties": False}}}
            for n, (_, d, p, _) in TOOLS.items()]


async def run_tool(name: str, s: Session, args: dict, lang: str, intent_hint: str | None = None) -> ToolOutput:
    executor, _, _, cap = TOOLS[name]
    try:
        out = await executor(s, {**args, "_intent": intent_hint}, lang)
        if intent_hint:
            out.intent = intent_hint
        return out
    except DepartmentAPIError as e:
        log.warning("Department API error in %s: %s", name, e)
        feature = CAPABILITIES[cap].feature if cap in CAPABILITIES else name
        card = _card("unavailable", {"feature": feature, "reason": str(e)})
        return ToolOutput(intent_hint or "UNKNOWN", {"error": str(e)}, [card], t("api_error", lang, reason=str(e)), status="error")
