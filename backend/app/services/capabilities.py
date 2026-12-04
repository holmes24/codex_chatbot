"""The 16 department endpoints the chatbot uses (from the supplied API documentation),
plus topics citizens may ask about for which NO endpoint was supplied."""
from __future__ import annotations

from dataclasses import asdict, dataclass

REWARD = "REWARD_API"
GRIEVANCE = "GRIEVANCE_API"


@dataclass(frozen=True)
class Capability:
    key: str
    feature: str
    api: str
    method: str
    path: str
    tested_by_team: bool
    note: str = ""


CAPABILITIES: dict[str, Capability] = {c.key: c for c in [
    Capability("vehicle_tracking", "Garbage van tracking", REWARD, "GET", "/api/Citizen/Get/AllCurrentUser?AppId=1", False,
               "Captured response had an empty data array; tracking structure pending confirmation."),
    Capability("district_list", "District list", GRIEVANCE, "GET", "/api/ULB/GetDistrictList", False),
    Capability("ulb_list", "ULB list", GRIEVANCE, "GET", "/api/ULB/GetULBList?disid={id}", False),
    Capability("grievance_types", "Grievance types", GRIEVANCE, "GET", "/api/ULB/GetGrievanceTypeListNew", False),
    Capability("zone_list", "Zone list", GRIEVANCE, "GET", "/api/ULB/GetZoneList?appid=1", False),
    Capability("citizen_profile", "Citizen details", REWARD, "GET", "/api/Account/GetCitizenById?Id={id}", False),
    Capability("grievance_submit", "Submit grievance", GRIEVANCE, "POST", "/api/Grievance/submit", True, "multipart/form-data with imageFile"),
    Capability("grievance_status", "Grievance status", GRIEVANCE, "GET", "/api/Grievance/checkGrievanceStatusByMobileNo?mobileNo={mobile}", False,
               "Response JSON not captured; shown as returned until confirmed."),
    Capability("city_idea", "My City My Idea", REWARD, "POST", "/api/SmartCitizen/MyCityMyIdea", True),
    Capability("blood_donor_registration", "Blood donor registration", REWARD, "POST", "/api/SmartCitizen/BloodDonorRegistration", False, "Requires walletId"),
    Capability("blood_donor_list", "Registered blood donors", REWARD, "GET", "/api/SmartCitizen/GetBloodDonorDetails", False),
    Capability("blood_request", "Blood request notification", REWARD, "POST", "/api/Citizen/SendBloodRequestNotification", True),
    Capability("toilet_locator", "Toilet locator", REWARD, "GET", "/api/SmartCitizen/GetToiletLocationDetails", True),
    Capability("toilet_feedback", "Toilet feedback", REWARD, "POST", "/api/SmartCitizen/ToiletFeedback", True, "Requires WalletId"),
    Capability("city_info", "My City information", REWARD, "GET", "/api/KnowYourCity/GetCityInfo", True),
    Capability("how_to_reach", "How to reach", REWARD, "GET", "/api/KnowYourCity/GetHowToReach", True),
]}

# Topics in the Citizen App for which the team has not supplied an API yet.
NOT_PROVIDED = {
    "payments": "SWM charges and payment history",
    "collection": "collection status and collection history",
    "notifications": "notifications",
    "grievance_edit": "editing or reopening a complaint",
    "bulk_waste": "bulk waste requests",
    "house_registration": "house registration",
}

API_KEY_NOTE = "Configure xApiKey for Reward and X-API-KEY for Grievance in backend/.env for live requests."


def capability_matrix() -> list[dict]:
    return [asdict(c) for c in CAPABILITIES.values()]
