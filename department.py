"""Adapters for the documented department APIs. Only session-bound identities reach these functions."""
import os
import re
from html import unescape
import httpx
from fastapi import HTTPException

MODE = os.getenv("CITIZEN_MODE", "demo")
if MODE not in {"demo", "live"}:
    raise RuntimeError("CITIZEN_MODE must be demo or live")
APP_ID = int(os.getenv("CITIZEN_APP_ID", "1"))
REWARD = "https://wbrewardapi.ictsbmwb.com/api/"
GRIEVANCE = "https://wbgrievanceapi.ictsbmwb.com/api/"
DEMO_PROFILE = dict(name="Demo Citizen", mobile="0000000000", email="demo@example.invalid",
                    houseId="DEMO-H042", address="12 Example Lane", wardName="Ward 4",
                    zoneName="Demo Zone", areaName="Example Area")
SAMPLE = {
    "Account/GetCitizenById": {"citizen": DEMO_PROFILE},
    "SmartCitizen/GetToiletLocationDetails": {"toiletLocDetails": [{"toiletId": 1, "toiletName": "Market public toilet", "toiletAddress": "Example Market Road"}]},
    "SmartCitizen/GetBloodDonorDetails": {"bloodDonorDetails": [{"bdR_Id": 1, "bD_Name": "Example Donor", "bD_BGType": "B+", "bD_District": "Example District"}]},
    "ULB/GetDistrictList": {"districtList": [{"disid": 1, "districtName": "Example District"}]},
    "ULB/GetGrievanceTypeListNew": {"grievanceTypeList": [{"categoryNameEn": "Waste collection", "issues": [{"issueId": 101, "issueNameEn": "Waste not collected"}]}]},
    "KnowYourCity/GetCityInfo": {"cityInfoDetails": [{"title": "Demo city", "cityinfo": "The market and civic centre are near the town square."}]},
    "KnowYourCity/GetHowToReach": {"howToReachData": {"byRoad": "Take the road to the example town square.", "byTrain": "Example Central is the nearest station."}}
}

def plain(text):
    return re.sub(r"\s+", " ", unescape(re.sub(r"<[^>]*>", " ", str(text or "")))).strip()

async def call(path, *, query=None, payload=None, multipart=None):
    if MODE == "demo":
        if path in SAMPLE:
            return SAMPLE[path]
        if payload is not None or multipart is not None:
            return {"code": 200, "status": "Success"}
        raise HTTPException(503, "This service has no demonstration data.")
    base = GRIEVANCE if path.startswith(("Grievance/", "ULB/")) else REWARD
    headers = {"AppId": str(APP_ID)}
    if os.getenv("DEPT_API_KEY"):
        headers[os.getenv("DEPT_API_KEY_HEADER", "ApiKey")] = os.environ["DEPT_API_KEY"]
    try:
        async with httpx.AsyncClient(timeout=15) as client:
            if multipart is not None:
                r = await client.post(base + path, files=multipart, headers=headers)
            elif payload is not None:
                r = await client.post(base + path, json=payload, headers=headers)
            else:
                r = await client.get(base + path, params=query, headers=headers)
            r.raise_for_status()
            data = r.json()
            if not isinstance(data, dict) or str(data.get("code", 200)) != "200" or str(data.get("status","success")).lower() not in ("success","true"):
                raise ValueError("department failure")
            return data
    except (ValueError, httpx.HTTPError):
        raise HTTPException(502, "The department service could not confirm the result. Check the Citizen App before retrying a submission.")
