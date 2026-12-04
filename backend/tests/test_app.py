import pytest

from app.agent.i18n import detect_language
from app.agent.intents import classify
from app.core.logging import redact
from tests.conftest import JPEG


def chat(client, auth, msg, sid="t1", lang="auto"):
    r = client.post("/api/v1/chat", json={"session_id": sid, "message": msg, "language": lang}, headers=auth)
    assert r.status_code == 200, r.text
    return r.json()


def confirm(client, auth, sid, action_id, fields=None, decision="confirm"):
    return client.post("/api/v1/chat/confirm", headers=auth, json={"session_id": sid, "action_id": action_id,
                                                                   "decision": decision, "fields": fields or {}}).json()


# ---------------------------------------------------------------- platform
def test_health(client):
    body = client.get("/health").json()
    assert body["status"] == "ok" and body["department_api"] == "mock" and body["rag"]["chunks"] > 0


def test_services_lists_exactly_the_16_documented_endpoints(client):
    body = client.get("/api/v1/services").json()
    assert len(body["endpoints"]) == 16
    assert {e["path"].split("?")[0] for e in body["endpoints"]} >= {"/api/Grievance/submit", "/api/SmartCitizen/ToiletFeedback"}


def test_auth_required(client):
    assert client.post("/api/v1/chat", json={"message": "hi"}).status_code == 401


def test_session_loads_citizen_from_GetCitizenById(client):
    r = client.post("/api/v1/auth/session", json={"citizen_id": 5}).json()
    assert r["citizen"]["house_id"] == "HSE-TEST-0005"
    assert client.post("/api/v1/auth/session", json={"citizen_id": 999}).status_code == 404


# ---------------------------------------------------------------- intents & language
@pytest.mark.parametrize("msg,intent", [
    ("Show my open complaints.", "CHECK_MY_COMPLAINTS"),
    ("Where is my garbage van?", "GARBAGE_VAN_TRACKING"),
    ("Register a cleanliness complaint.", "REGISTER_GRIEVANCE"),
    ("Garbage hasn't been collected for three days", "REGISTER_GRIEVANCE"),
    ("Show my house details.", "HOUSE_DETAILS"),
    ("Find nearby public toilets.", "TOILET_LOCATOR"),
    ("How do I raise a complaint?", "GENERAL_INFORMATION"),
    ("Find B+ donors", "BLOOD_DONOR_SEARCH"),
    ("I want to register as a blood donor", "BLOOD_DONOR_REGISTRATION"),
    ("How to reach the city by train?", "CITY_INFORMATION"),
    ("What is the status of complaint SWM20261119113128705", "CHECK_GRIEVANCE_STATUS"),
    ("Check my payment status.", "PAYMENT_STATUS"),
    ("What is the status of my complaint?", "CHECK_GRIEVANCE_STATUS"),
    ("What is SWM?", "GENERAL_INFORMATION"),
    ("আমার গাড়ি কোথায়?", "GARBAGE_VAN_TRACKING"),
    ("मेरी शिकायतें दिखाओ", "CHECK_MY_COMPLAINTS"),
])
def test_classify(msg, intent):
    assert classify(msg) == intent


def test_language_detection():
    assert detect_language("Where is my van?") == "en"
    assert detect_language("আমার অভিযোগ দেখাও") == "bn"
    assert detect_language("मेरी शिकायत") == "hi"


def test_redaction():
    out = redact("call 9876543210 or mail a.b@example.com Bearer abc.def")
    assert "9876543210" not in out and "example.com" not in out and "abc.def" not in out


# ---------------------------------------------------------------- chat over the documented APIs
def test_profile(client, auth):
    r = chat(client, auth, "Show my house details")
    assert r["cards"][0]["type"] == "profile" and r["cards"][0]["data"]["houseId"] == "HSE-TEST-0005"
    assert "9000000005" not in str(r)  # mobile is masked


def test_vehicle_tracking_empty_data_is_reported_honestly(client, auth):
    r = chat(client, auth, "Where is my garbage van?")
    assert r["intent"] == "GARBAGE_VAN_TRACKING" and r["status"] == "no_data" and not r["cards"]


def test_services_without_api_are_declined(client, auth):
    for q in ("Check my payment status", "Was my house collected today?", "Show my notifications"):
        r = chat(client, auth, q)
        assert r["status"] == "unavailable" and "not connected" in r["message"]


def test_toilets_and_city(client, auth):
    assert chat(client, auth, "Find public toilets")["cards"][0]["data"][0]["toiletName"] == "Bengal Sbm"
    assert chat(client, auth, "How to reach by train?")["cards"][0]["type"] == "how_to_reach"
    assert chat(client, auth, "Tell me about heritage")["cards"][0]["type"] == "city_info"


def test_donor_privacy(client, auth):
    r = chat(client, auth, "Find B+ donors")
    donors = r["cards"][0]["data"]
    assert donors and all(d["bD_BGType"] == "B+" for d in donors)
    assert all("bD_Mo_NO" not in d and "bD_Emailid" not in d and "bD_Address" not in d for d in donors)


def test_rag_answer_with_sources_and_safe_failure(client, auth):
    r = chat(client, auth, "How do I raise a complaint?")
    assert r["sources"] and r["sources"][0]["document_id"] == "grievance_guide"
    r = chat(client, auth, "What is the property tax rebate for senior citizens in 2027?")
    assert not r["sources"] and r["intent"] == "UNKNOWN"


def test_rag_prefers_citizen_language(client, auth):
    r = chat(client, auth, "অভিযোগ কীভাবে জানাবেন?")
    assert r["language"] == "bn" and r["sources"][0]["document_id"] == "grievance_guide_bn"
    assert r["sources"][0]["section"] == "কীভাবে পরিচ্ছন্নতা অভিযোগ জানাবেন"
    r = chat(client, auth, "शिकायत कैसे दर्ज करें?")
    assert r["language"] == "hi" and r["sources"][0]["document_id"] == "grievance_guide_hi"


def test_grievance_submit_then_status(client, auth):
    r = chat(client, auth, "Garbage hasn't been collected for three days", sid="g1")
    assert r["requires_confirmation"]
    action = r["actions"][0]
    assert action["fields"]["issue_id"] == 104  # from GetGrievanceTypeListNew

    bad = confirm(client, auth, "g1", action["action_id"])
    assert bad["status"] == "validation_error" and {"photo_upload_id", "landmark"} <= set(bad["errors"])
    assert client.post("/api/v1/chat/upload", headers=auth, files={"file": ("x.jpg", b"not an image", "image/jpeg")}).status_code == 415
    up = client.post("/api/v1/chat/upload", headers=auth, files={"file": ("p.jpg", JPEG, "image/jpeg")}).json()

    ok = confirm(client, auth, "g1", action["action_id"], {"landmark": "Near the park", "photo_upload_id": up["upload_id"]})
    assert ok["status"] == "success" and ok["result"]["complaintNo"].startswith("SWM")
    assert confirm(client, auth, "g1", action["action_id"])["status"] == "duplicate"

    st = chat(client, auth, "Show my complaints", sid="g1")
    assert st["cards"][0]["type"] == "records"
    assert any(rec["complaintNo"] == ok["result"]["complaintNo"] for rec in st["cards"][0]["data"]["records"])


def test_toilet_feedback_and_blood_request(client, auth):
    r = chat(client, auth, "Rate toilet as Good", sid="tf")
    ok = confirm(client, auth, "tf", r["actions"][0]["action_id"], {"toilet_id": 1, "rating": "Good"})
    assert ok["status"] == "success" and "Feedback Submit Successfully Done" in ok["message"]

    r = chat(client, auth, "I need blood, request an O+ donor", sid="br")
    ok = confirm(client, auth, "br", r["actions"][0]["action_id"], {"donor_id": 69})
    assert ok["status"] == "success" and "Device" in ok["message"]


def test_cancel_and_session_isolation(client, auth):
    other = {"Authorization": "Bearer " + client.post("/api/v1/auth/session", json={"citizen_id": 5}).json()["token"]}
    r = chat(client, auth, "I want to give feedback for a toilet", sid="iso")
    aid = r["actions"][0]["action_id"]
    assert confirm(client, other, "iso", aid, {"toilet_id": 1, "rating": "Good"})["status"] == "error"
    assert confirm(client, auth, "iso", aid, decision="cancel")["status"] == "cancelled"


def test_history(client, auth):
    chat(client, auth, "Find public toilets", sid="h1")
    assert any(c["session_id"] == "h1" for c in client.get("/api/v1/chat/history", headers=auth).json()["conversations"])
