"""Execution of confirmed actions against the documented department APIs.

* Runs only after the citizen explicitly confirms a pending action the server created.
* Every field is validated server-side; identity fields (mobile, house, wallet, user id) come from the session.
* Duplicate protection: an action executes at most once; an identical complaint is blocked for 10 minutes.
* Success is reported only when the department API returns code 200.
"""
from __future__ import annotations

import hashlib
import re
import time
from datetime import date

from app.agent.i18n import t
from app.core.config import get_settings
from app.core.security import Session
from app.integrations.department import DepartmentAPIError, GrievanceAPI, RewardAPI
from app.tools.engine import source

DUPLICATE_WINDOW = 600


class ValidationError(Exception):
    def __init__(self, errors: dict[str, str]):
        super().__init__("validation failed")
        self.errors = errors


def _req(fields: dict, key: str, errors: dict, label: str, min_len: int = 1, max_len: int = 1000) -> str:
    v = str(fields.get(key) or "").strip()
    if len(v) < min_len:
        errors[key] = f"{label} is required" + (f" (at least {min_len} characters)" if min_len > 1 else "")
    elif len(v) > max_len:
        errors[key] = f"{label} must be at most {max_len} characters"
    return v


async def _grievance(s: Session, action: dict, f: dict) -> dict:
    errors: dict[str, str] = {}
    types = action["options"]["grievance_types"]
    issue = next(((i, c) for c in types for i in c.get("issues", []) if str(i["issueId"]) == str(f.get("issue_id"))), None)
    if not issue:
        errors["issue_id"] = "Select a grievance type"
    desc = _req(f, "description", errors, "Description", 10, 1000)
    addr = _req(f, "address", errors, "Address", 5, 300)
    landmark = _req(f, "landmark", errors, "Landmark", 2, 150)
    pincode = str(f.get("pincode") or "").strip()
    if pincode and not re.fullmatch(r"\d{6}", pincode):
        errors["pincode"] = "PIN code must be 6 digits"
    district = next((d for d in action["options"]["districts"] if str(d["disid"]) == str(f.get("district_id"))), None)
    if not district:
        errors["district_id"] = "Select a district"
    zone = next((z for z in action["options"]["zones"] if str(z.get("zoneId")) == str(f.get("zone_id"))), None)
    upload = s.uploads.get(str(f.get("photo_upload_id") or ""))
    if not upload:
        errors["photo_upload_id"] = "Attach a photo of the problem"
    if errors:
        raise ValidationError(errors)

    recent = s.state.setdefault("fingerprints", {})
    fingerprint = hashlib.sha256(f"{issue[0]['issueId']}|{desc.lower()}|{addr.lower()}".encode()).hexdigest()
    if time.time() - recent.get(fingerprint, 0) < DUPLICATE_WINDOW:
        raise ValidationError({"_": "An identical complaint was submitted in the last 10 minutes. It was not submitted again."})

    c = s.citizen
    names = (c.name or "").split()
    form = {  # documented multipart fields
        "AppId": str(get_settings().dept_app_id), "DistrictId": str(district["disid"]),
        "FirstName": names[0] if names else "", "MiddleName": " ".join(names[1:-1]) if len(names) > 2 else "",
        "LastName": names[-1] if len(names) > 1 else "", "MobileNo": c.mobile, "ComplaintTypeId": str(issue[0]["issueId"]),
        "Description": desc, "Address": addr, "Pincode": pincode, "HouseId": c.house_id, "Landmark": landmark,
        "Salutation": "", "ZoneId": str(zone["zoneId"]) if zone else "", "EmailId": c.email, "WardId": "",
        "WardName": c.ward_name or "", "ZoneName": zone["zoneName"] if zone else "",
    }
    body = await GrievanceAPI().submit_grievance(form, (upload["filename"], upload["data"], upload["content_type"]))
    data = body.get("data") or {}
    if not data.get("complaintNo"):
        raise DepartmentAPIError("The department did not return a complaint number.", 200, body)
    recent[fingerprint] = time.time()
    s.uploads.pop(str(f.get("photo_upload_id")), None)
    return {"complaintId": data.get("complaintId"), "complaintNo": data["complaintNo"], "currentLevel": data.get("currentLevel"),
            "dueDate": data.get("dueDate"), "message": body.get("message"), "category": issue[1]["categoryNameEn"],
            "issue": issue[0]["issueNameEn"]}


async def _toilet_feedback(s: Session, action: dict, f: dict) -> dict:
    errors = {}
    toilet = next((r for r in action["options"]["toilets"] if str(r["toiletId"]) == str(f.get("toilet_id"))), None)
    if not toilet:
        errors["toilet_id"] = "Select a toilet"
    rating = f.get("rating")
    if rating not in ("Good", "Average", "Moderate", "Poor"):
        errors["rating"] = "Choose a rating"
    if errors:
        raise ValidationError(errors)
    body = await RewardAPI().toilet_feedback(feedback=rating, toilet_id=toilet["toiletId"], wallet_id=s.citizen.wallet_id)
    return {"message": body.get("message"), "toiletName": toilet["toiletName"], "rating": rating}


async def _donor(s: Session, action: dict, f: dict) -> dict:
    errors: dict[str, str] = {}
    name = _req(f, "name", errors, "Full name", 2, 100)
    try:
        age = int(f.get("age"))
        if not 18 <= age <= 65:
            errors["age"] = "Donors must be 18 to 65 years old"
    except (TypeError, ValueError):
        errors["age"] = "Enter age"
        age = 0
    if f.get("gender") not in ("Male", "Female", "Other"):
        errors["gender"] = "Select gender"
    mobile = re.sub(r"\D", "", str(f.get("mobile") or ""))
    if not re.fullmatch(r"[6-9]\d{9}", mobile):
        errors["mobile"] = "Enter a valid 10-digit mobile number"
    email = str(f.get("email") or "").strip()
    if email and not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
        errors["email"] = "Enter a valid email"
    addr = _req(f, "address", errors, "Address", 5, 300)
    if f.get("blood_group") not in action["options"]["blood_groups"]:
        errors["blood_group"] = "Select blood group"
    last = str(f.get("last_donation_date") or "").strip()
    if last:
        try:
            if date.fromisoformat(last) > date.today():
                errors["last_donation_date"] = "Date cannot be in the future"
        except ValueError:
            errors["last_donation_date"] = "Use YYYY-MM-DD"
    if errors:
        raise ValidationError(errors)
    body = await RewardAPI().blood_donor_registration(address=addr, age=age, bg_type=f["blood_group"], email=email, gender=f["gender"],
                                                      last_bd_date=last, mobile=mobile, name=name, wallet_id=s.citizen.wallet_id)
    return {"message": body.get("message")}


async def _blood_request(s: Session, action: dict, f: dict) -> dict:
    donor = next((d for d in action["options"]["donors"] if str(d["bdR_Id"]) == str(f.get("donor_id"))), None)
    if not donor:
        raise ValidationError({"donor_id": "Select a donor"})
    body = await RewardAPI().send_blood_request_notification(blood_donor_id=donor["bdR_Id"], user_id=s.citizen.citizen_id)
    return {"message": body.get("message"), "donor": donor["bD_Name"], "blood_group": donor["bD_BGType"]}


async def _city_idea(s: Session, action: dict, f: dict) -> dict:
    errors: dict[str, str] = {}
    if f.get("category") not in action["options"]["categories"]:
        errors["category"] = "Select a category"
    remark = _req(f, "remark", errors, "Remark", 10, 1000)
    addr = _req(f, "address", errors, "Address", 5, 300)
    if errors:
        raise ValidationError(errors)
    c = s.citizen
    body = await RewardAPI().my_city_my_idea(address=addr, category=f["category"], email=c.email, mobile=c.mobile, name=c.name, remark=remark)
    return {"message": body.get("message")}


EXECUTORS = {"grievance_submit": _grievance, "toilet_feedback": _toilet_feedback, "blood_donor_registration": _donor,
             "blood_request": _blood_request, "city_idea": _city_idea}
INTENT_OF = {"grievance_submit": "REGISTER_GRIEVANCE", "toilet_feedback": "TOILET_FEEDBACK", "blood_donor_registration": "BLOOD_DONOR_REGISTRATION",
             "blood_request": "BLOOD_REQUEST", "city_idea": "MY_CITY_IDEA"}


async def execute_action(s: Session, conversation_id: str, action_id: str, decision: str, fields: dict, lang: str) -> dict:
    base = {"session_id": conversation_id, "language": lang, "actions": [], "requires_confirmation": False, "sources": [],
            "source": source(), "engine": "action"}
    with s.lock:
        action = s.actions.get(action_id)
        if not action:
            return {**base, "message": "This request has expired or was not found.", "intent": "UNKNOWN", "cards": [], "status": "error"}
        intent = INTENT_OF[action["type"]]
        if action["status"] in ("submitting", "completed"):
            return {**base, "message": "This request was already submitted; it was not sent again.", "intent": intent,
                    "cards": [], "status": "duplicate", "result": action.get("result")}
        if decision == "cancel":
            action["status"] = "cancelled"
            msg = t("cancelled", lang)
            s.conversations.setdefault(conversation_id, []).append({"role": "assistant", "content": msg, "ts": time.time()})
            return {**base, "message": msg, "intent": intent, "cards": [], "status": "cancelled"}
        action["status"] = "submitting"

    try:
        result = await EXECUTORS[action["type"]](s, action, {**action["fields"], **(fields or {})})
    except ValidationError as e:
        action["status"] = "pending"
        return {**base, "message": "Please fix the highlighted fields.", "intent": intent, "cards": [], "status": "validation_error",
                "errors": e.errors, "action_id": action_id}
    except DepartmentAPIError as e:
        # POSTs are never retried automatically. If the server answered, the request was rejected and the citizen may retry;
        # on a transport error the outcome is unknown, so the action is locked to avoid duplicates.
        unknown = e.status_code is None
        action["status"] = "failed" if unknown else "pending"
        msg = t("api_error", lang, reason=str(e))
        if unknown:
            msg += " The outcome is unknown; please check your complaint status before trying again."
        return {**base, "message": msg, "intent": intent, "cards": [], "status": "error", "action_id": action_id}

    action["status"] = "completed"
    action["result"] = result
    if action["type"] == "grievance_submit":
        msg = t("submitted_grievance", lang, no=result["complaintNo"], level=result.get("currentLevel") or "-", due=result.get("dueDate") or "-")
    else:
        msg = t("submitted", lang, message=result.get("message") or "")
    card = {"type": "receipt", "data": {"action_type": action["type"], "title": action["title"], **result}, "source": source()}
    s.conversations.setdefault(conversation_id, []).append({"role": "assistant", "content": msg, "ts": time.time(), "intent": intent, "cards": [card]})
    return {**base, "message": msg, "intent": intent, "cards": [card], "status": "success", "result": result}
