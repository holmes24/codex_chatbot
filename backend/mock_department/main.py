"""MOCK of the West Bengal department APIs - for local testing only.

Serves the 16 endpoints from West_Bengal_Citizen_API_Integration_Documentation.docx with the
documented paths and the documented sample response shapes, so the chatbot runs against the
real API contract until the department API key is available.

Used in-process when DEPARTMENT_API_MODE=mock (default). It can also run standalone:
    python -m uvicorn mock_department.main:app --port 8100

Values in angle brackets in the document (<citizen_name>, ...) are replaced with obvious test values.
Grievance categories 2-7 are taken from the Citizen App screenshots; their issue IDs are MOCK values
(the document only shows category 1 with issues 101-105).
"""
from __future__ import annotations

import itertools
from datetime import datetime, timedelta

from fastapi import FastAPI, File, Form, Header, UploadFile

app = FastAPI(title="MOCK West Bengal Department APIs")

MSG = {"messageMar": "", "messageHindi": ""}
_ids = itertools.count(248)
_complaints: list[dict] = []

CITIZENS = {
    5: {"name": "Test Citizen", "mobile": "9000000005", "email": "test.citizen@example.invalid", "dob": "01-01-1990",
        "gender": "M", "houseId": "HSE-TEST-0005", "address": "Block G Venkatesh Nagar, Nandanvan",
        "wardName": None, "zoneName": None, "areaName": "Nandanvan", "ulbName": "West Bengal Testing ULB"},
}


def ok(message: str, **body):
    return {"code": 200, "status": "Success", "message": message, **MSG, **body}


def _issues(base: int, names: list[str]) -> list[dict]:
    return [{"issueId": base + i, "issueNameEn": n, "issueNameMr": ""} for i, n in enumerate(names)]


GRIEVANCE_TYPES = [
    {"categoryId": 1, "categoryNameEn": "Door-to-Door Waste Collection", "categoryNameMr": "বাড়ি বাড়ি বর্জ্য সংগ্রহ", "issues": [
        {"issueId": 101, "issueNameEn": "Waste not collected", "issueNameMr": "বর্জ্য সংগ্রহ করা হয়নি"},
        {"issueId": 102, "issueNameEn": "Irregular collection", "issueNameMr": "অনিয়মিত বর্জ্য সংগ্রহ"},
        {"issueId": 103, "issueNameEn": "Partial collection", "issueNameMr": "আংশিক বর্জ্য সংগ্রহ"},
        {"issueId": 104, "issueNameEn": "Missed collection for multiple days", "issueNameMr": "একাধিক দিন ধরে বর্জ্য সংগ্রহ করা হয়নি"},
        {"issueId": 105, "issueNameEn": "Collector did not visit lane/house", "issueNameMr": "বর্জ্য সংগ্রহকারী গলি / বাড়িতে আসেনি"}]},
    {"categoryId": 2, "categoryNameEn": "Street Sweeping & Cleaning", "categoryNameMr": "",
     "issues": _issues(201, ["Street not cleaned", "Irregular sweeping", "Litter accumulation"])},
    {"categoryId": 3, "categoryNameEn": "Drainage / Sewerage Issues", "categoryNameMr": "",
     "issues": _issues(301, ["Drain is choked / Sewer is clogged", "Water is overflowing from the drain",
                             "Drain cleaning is not being done", "Foul smell due to drain water"])},
    {"categoryId": 4, "categoryNameEn": "Bulk Waste / Special Waste", "categoryNameMr": "",
     "issues": _issues(401, ["Construction & demolition waste not lifted", "Garden / horticulture waste not collected", "Dead animal lifting issue"])},
    {"categoryId": 5, "categoryNameEn": "Behaviour Issues", "categoryNameMr": "", "issues": _issues(501, ["Misbehavior by staff", "Demand for tips"])},
    {"categoryId": 6, "categoryNameEn": "Sanitation Infrastructure", "categoryNameMr": "", "issues": _issues(601, ["Open dumping", "Burning of waste"])},
    {"categoryId": 7, "categoryNameEn": "Other", "categoryNameMr": "", "issues": _issues(701, ["Other"])},
]

ZONES = ["North 24 Parganas", "South 24 Parganas", "Bankura", "Birbhum", "CoochBehar", "Dakshin Dinajpur", "Darjeeling", "Hooghly",
         "Howrah", "Jalpaiguri", "Jhargram", "Kalimpong", "Kolkata", "Malda", "Murshidabad", "Nadia", "Paschim Bardhaman",
         "Purba Bardhaman", "Paschim Medinipur", "Purba Medinipur", "Purulia", "Uttar Dinajpur", "Alipurduar", "Test Zone"]

DONORS = [
    {"bdR_Id": 67, "reg_Datetime": "2026-11-19T11:41:59.813", "bD_Name": "Test Donor A", "bD_Age": 25, "bD_Gender": "Male",
     "bD_Mo_NO": "9000000067", "bD_Emailid": "donor.a@example.invalid", "bD_Address": "Kolkata", "bD_District": "Kolkata",
     "bD_State": "West Bengal", "bD_BGType": "A-", "bD_LBD_Date": "2026-11-09"},
    {"bdR_Id": 68, "reg_Datetime": "2026-11-19T12:10:00", "bD_Name": "Test Donor B", "bD_Age": 31, "bD_Gender": "Female",
     "bD_Mo_NO": "9000000068", "bD_Emailid": "", "bD_Address": "Howrah", "bD_District": "Kolkata",
     "bD_State": "West Bengal", "bD_BGType": "B+", "bD_LBD_Date": "2026-06-01"},
    {"bdR_Id": 69, "reg_Datetime": "2026-11-20T09:00:00", "bD_Name": "Test Donor C", "bD_Age": 40, "bD_Gender": "Male",
     "bD_Mo_NO": "9000000069", "bD_Emailid": "", "bD_Address": "Kolkata", "bD_District": "Kolkata",
     "bD_State": "West Bengal", "bD_BGType": "O+", "bD_LBD_Date": "2026-03-15"},
]


# ---------------- Grievance API
@app.get("/api/ULB/GetDistrictList")
def district_list():
    return ok("District List fetched successfully", districtList=[{"disid": 1, "districtName": "Kolkata", "districtNameMar": "কলকাতা"}])


@app.get("/api/ULB/GetULBList")
def ulb_list(disid: int):
    return ok("ULB List Get Successfully", ulbList=[{"appid": 1, "ulbName": "West Bengal Testing ULB", "ulbNameMar": "ওয়েস্ট বেঙ্গল টেস্টিং ইউএলবি"}])


@app.get("/api/ULB/GetGrievanceTypeListNew")
def grievance_types():
    return ok("Grievance type list fetched successfully", grievanceTypeList=GRIEVANCE_TYPES)


@app.get("/api/ULB/GetZoneList")
def zone_list(appid: int):
    # Envelope not shown in the document (only a zoneId/zoneName table).
    return ok("Zone List fetched successfully", zoneList=[{"zoneId": i + 1, "zoneName": n} for i, n in enumerate(ZONES)])


@app.post("/api/Grievance/submit")
async def submit(AppId: str = Form(...), DistrictId: str = Form(""), FirstName: str = Form(""), MiddleName: str = Form(""),
                 LastName: str = Form(""), MobileNo: str = Form(...), ComplaintTypeId: str = Form(...), Description: str = Form(...),
                 Address: str = Form(""), Pincode: str = Form(""), HouseId: str = Form(""), Landmark: str = Form(""),
                 Salutation: str = Form(""), ZoneId: str = Form(""), EmailId: str = Form(""), WardId: str = Form(""),
                 WardName: str = Form(""), ZoneName: str = Form(""), imageFile: UploadFile = File(...)):
    now = datetime.now()
    rec = {"complaintId": next(_ids), "complaintNo": f"SWM{now:%Y%m%d%H%M%S%f}"[:20], "currentLevel": "ULB",
           "dueDate": (now + timedelta(hours=24)).isoformat()}
    _complaints.append({**rec, "mobileNo": MobileNo, "complaintTypeId": ComplaintTypeId, "description": Description,
                        "address": Address, "landmark": Landmark, "submittedOn": now.isoformat(timespec="seconds")})
    return ok("Complaint submitted successfully with image. Your grievance will be resolved within 24 Hours.", data=rec)


@app.get("/api/Grievance/checkGrievanceStatusByMobileNo")
def grievance_status(mobileNo: str):
    # The real response body is NOT documented. This mock returns the complaints submitted to the mock.
    return ok("MOCK - real response format not documented", data=[c for c in _complaints if c["mobileNo"] == mobileNo])


# ---------------- Reward API
@app.get("/api/Citizen/Get/AllCurrentUser")
def all_current_user(AppId: int):
    return ok("Data Fetch Successfully Done", data=[])  # documented capture: empty array


@app.get("/api/Account/GetCitizenById")
def citizen_by_id(Id: int):
    c = CITIZENS.get(Id)
    if not c:
        return {"code": 404, "status": "error", "message": "Citizen not found"}
    return ok("Citizen Details Found", citizen=c)


@app.post("/api/SmartCitizen/MyCityMyIdea")
def city_idea(body: dict, appid: str | None = Header(default=None, alias="AppId")):
    return ok("Your Idea Submitted Successfully")


@app.post("/api/SmartCitizen/BloodDonorRegistration")
def donor_registration(body: dict):
    return ok("Blood Donor Registration Successfully Done")


@app.get("/api/SmartCitizen/GetBloodDonorDetails")
def donors():
    return ok("Blood Donor Registration Details Fetched Successfully", bloodDonorDetails=DONORS)


@app.post("/api/Citizen/SendBloodRequestNotification")
def blood_request(body: dict):
    return ok("Blood Request Notification Sent Successfully To 3 Device(s)")


@app.get("/api/SmartCitizen/GetToiletLocationDetails")
def toilets():
    return ok("Get Toilet Location Details Successfully Done", toiletLocDetails=[
        {"toiletId": 1, "regDatetime": "2026-08-11T16:59:05.743", "toiletName": "Bengal Sbm",
         "toiletAddress": "Block G Venkatesh Nagar, Nandanvan, Bengal", "latitude": 22.57984014, "longitude": 88.34250614}])


@app.post("/api/SmartCitizen/ToiletFeedback")
def toilet_feedback(body: dict):
    return ok("Feedback Submit Successfully Done")


@app.get("/api/KnowYourCity/GetCityInfo")
def city_info():
    cats = ["City Info", "Heritage", "Tourism", "Culture", "Food", "Nature"]
    return ok("Get City Information Successfully Done", cityInfoDetails=[
        {"cityinfo": f"<p>[MOCK] {c} description from the GetCityInfo API.</p>", "title": "My City" if i == 0 else c,
         "cityAttractionId": i + 1, "cityAttraction": c, "cityImages": []} for i, c in enumerate(cats)])


@app.get("/api/KnowYourCity/GetHowToReach")
def how_to_reach():
    return ok("How To Reach Data Successfully Found", howToReachData={
        "byRoad": "[MOCK] Road travel information", "byRoadImgUrl": "https://wbrewardimages.ictsbmwb.com/Images/HowToReachImages/img_road.png",
        "byTrain": "[MOCK] Train travel information", "byTrainImgUrl": "https://wbrewardimages.ictsbmwb.com/Images/HowToReachImages/img_train.png",
        "byAir": "[MOCK] Air travel information", "byAirImgUrl": "https://wbrewardimages.ictsbmwb.com/Images/HowToReachImages/img_plane.png"})
