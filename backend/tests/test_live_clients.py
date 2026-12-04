"""Verifies the department clients send exactly the documented requests to the real URLs (mocked transport, no network)."""
import asyncio

import httpx
import pytest

from app.integrations import department
from app.integrations.department import DepartmentAPIError, GrievanceAPI, RewardAPI


@pytest.fixture()
def captured(monkeypatch):
    calls = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        if "GetGrievanceTypeListNew" in request.url.path:
            return httpx.Response(200, json={"code": 200, "status": "Success", "grievanceTypeList": []})
        if "Grievance/submit" in request.url.path:
            return httpx.Response(200, json={"code": 200, "status": "Success", "message": "ok",
                                             "data": {"complaintId": 247, "complaintNo": "SWM1", "currentLevel": "ULB", "dueDate": "2026-11-20"}})
        if "ToiletFeedback" in request.url.path:
            return httpx.Response(200, json={"code": 401, "status": "error", "message": "Api Key was not provided"})
        return httpx.Response(200, json={"code": 200, "status": "Success"})

    real = httpx.AsyncClient

    def factory(*a, **kw):
        kw["transport"] = httpx.MockTransport(handler)
        return real(*a, **kw)

    monkeypatch.setattr(department.httpx, "AsyncClient", factory)
    from app.core.config import get_settings
    monkeypatch.setattr(get_settings(), "department_api_mode", "live")  # verify the real department URLs
    return calls


def test_grievance_types_request(captured):
    asyncio.run(GrievanceAPI().get_grievance_type_list())
    req = captured[0]
    assert str(req.url) == "https://wbgrievanceapi.ictsbmwb.com/api/ULB/GetGrievanceTypeListNew"
    assert req.headers["AppId"] == "1"


def test_submit_is_multipart_with_documented_fields(captured):
    res = asyncio.run(GrievanceAPI().submit_grievance({"AppId": "1", "ComplaintTypeId": "104", "Description": "x"}, ("img.jpg", b"\xff\xd8\xff", "image/jpeg")))
    req = captured[0]
    body = req.read().decode("latin1")
    assert req.method == "POST" and "multipart/form-data" in req.headers["content-type"]
    for field in ("AppId", "DistrictId", "FirstName", "ComplaintTypeId", "HouseId", "ZoneName", "imageFile"):
        assert f'name="{field}"' in body
    assert res["data"]["complaintNo"] == "SWM1"
    assert len(captured) == 1  # POST never retried


def test_error_code_in_body_raises(captured):
    with pytest.raises(DepartmentAPIError):
        asyncio.run(RewardAPI().toilet_feedback(feedback="Good", toilet_id=1, wallet_id="w"))


def test_toilet_feedback_payload(captured):
    import json
    try:
        asyncio.run(RewardAPI().toilet_feedback(feedback="Good", toilet_id=1, wallet_id="w"))
    except DepartmentAPIError:
        pass
    assert json.loads(captured[0].content) == {"Feedback": "Good", "ToiletId": 1, "WalletId": "w"}
    assert captured[0].headers["AppId"] == "1"
