"""HTTP clients for the documented West Bengal department APIs.

Every path, method, header and payload field name below is taken verbatim from
West_Bengal_Citizen_API_Integration_Documentation.docx. Nothing is invented.

Notes from the document:
  * Reward API GET endpoints use the header `AppId: 1` (unless AppId is a query parameter).
  * JSON POSTs use Content-Type: application/json plus the AppId header.
  * Grievance submission is multipart/form-data with an `imageFile` part.
  * POST requests are NEVER retried automatically (non-idempotent).
"""
from __future__ import annotations

import logging
from typing import Any

import httpx

from app.core.config import get_settings

log = logging.getLogger(__name__)


class DepartmentAPIError(Exception):
    def __init__(self, message: str, status_code: int | None = None, payload: Any = None):
        super().__init__(message)
        self.status_code = status_code
        self.payload = payload


class _BaseClient:
    def __init__(self, base_url: str, key: str, header: str):
        s = get_settings()
        self.base_url = base_url.rstrip("/")
        self.app_id = s.dept_app_id
        self.timeout = httpx.Timeout(s.dept_timeout_seconds, connect=10.0)
        self._api_key = key
        self._api_key_header = header

    def _client(self) -> httpx.AsyncClient:
        if get_settings().is_mock:
            # In-process mock of the documented endpoints (backend/mock_department) - no network involved.
            from mock_department.main import app as mock_app
            return httpx.AsyncClient(timeout=self.timeout, transport=httpx.ASGITransport(app=mock_app))
        return httpx.AsyncClient(timeout=self.timeout)

    def _headers(self, json_body: bool = False) -> dict[str, str]:
        headers = {"AppId": str(self.app_id), "Accept": "application/json"}
        if json_body:
            headers["Content-Type"] = "application/json"
        if self._api_key:
            headers[self._api_key_header] = self._api_key
        return headers

    async def _parse(self, resp: httpx.Response) -> Any:
        try:
            body = resp.json()
        except ValueError:
            body = {"raw": resp.text[:500]}
        if resp.status_code >= 400:
            msg = body.get("message") if isinstance(body, dict) else None
            raise DepartmentAPIError(msg or f"Department API returned HTTP {resp.status_code}", resp.status_code, body)
        if isinstance(body, dict) and body.get("code") not in (None, 200):
            raise DepartmentAPIError(body.get("message") or "Department API reported an error", body.get("code"), body)
        return body

    async def get(self, path: str, params: dict[str, Any] | None = None, *, headers: dict[str, str] | None = None) -> Any:
        url = f"{self.base_url}{path}"
        last_exc: Exception | None = None
        for attempt in range(2):  # GET is idempotent: one retry on transport errors only
            try:
                async with self._client() as client:
                    resp = await client.get(url, params=params, headers={**self._headers(), **(headers or {})})
                return await self._parse(resp)
            except httpx.TransportError as exc:
                last_exc = exc
                log.warning("GET %s transport error (attempt %d): %s", path, attempt + 1, exc)
        raise DepartmentAPIError(f"Department API unreachable: {last_exc}")

    async def post_json(self, path: str, body: dict[str, Any]) -> Any:
        url = f"{self.base_url}{path}"
        try:
            async with self._client() as client:
                resp = await client.post(url, json=body, headers=self._headers(json_body=True))
        except httpx.TransportError as exc:
            # Not retried: the request may have reached the server.
            raise DepartmentAPIError(f"Department API unreachable; submission state unknown: {exc}") from exc
        return await self._parse(resp)


class GrievanceAPI(_BaseClient):
    """https://wbgrievanceapi.ictsbmwb.com"""

    def __init__(self) -> None:
        s = get_settings()
        super().__init__(s.grievance_url, s.grievance_api_key, "X-API-KEY")

    async def get_district_list(self) -> Any:
        return await self.get("/api/ULB/GetDistrictList")

    async def get_ulb_list(self, disid: int) -> Any:
        return await self.get("/api/ULB/GetULBList", {"disid": disid}, headers={"disid": str(disid)})

    async def get_grievance_type_list(self) -> Any:
        return await self.get("/api/ULB/GetGrievanceTypeListNew")

    async def get_zone_list(self) -> Any:
        return await self.get("/api/ULB/GetZoneList", {"appid": self.app_id})

    async def check_grievance_status_by_mobile(self, mobile_no: str) -> Any:
        # Response JSON structure is NOT documented; callers must treat it as unverified raw data.
        return await self.get("/api/Grievance/checkGrievanceStatusByMobileNo", {"mobileNo": mobile_no}, headers={"mobileNo": mobile_no})

    async def submit_grievance(self, form: dict[str, str], image: tuple[str, bytes, str]) -> Any:
        """POST /api/Grievance/submit (multipart/form-data). Field names exactly as documented."""
        documented_fields = [
            "AppId", "DistrictId", "FirstName", "MiddleName", "LastName", "MobileNo", "ComplaintTypeId",
            "Description", "Address", "Pincode", "HouseId", "Landmark", "Salutation", "ZoneId", "EmailId",
            "WardId", "WardName", "ZoneName",
        ]
        data = {k: str(form.get(k, "") or "") for k in documented_fields}
        url = f"{self.base_url}/api/Grievance/submit"
        headers = {"Accept": "application/json"}
        if self._api_key:
            headers[self._api_key_header] = self._api_key
        try:
            async with self._client() as client:
                resp = await client.post(url, data=data, files={"imageFile": image}, headers=headers)
        except httpx.TransportError as exc:
            raise DepartmentAPIError(f"Department API unreachable; submission state unknown: {exc}") from exc
        return await self._parse(resp)


class RewardAPI(_BaseClient):
    """https://wbrewardapi.ictsbmwb.com"""

    def __init__(self) -> None:
        s = get_settings()
        super().__init__(s.reward_url, s.reward_api_key, "xApiKey")

    async def get_all_current_user(self) -> Any:
        # Garbage van tracking. Captured response had an empty `data` array; structure unconfirmed.
        return await self.get("/api/Citizen/Get/AllCurrentUser", {"AppId": self.app_id})

    async def get_citizen_by_id(self, citizen_id: int) -> Any:
        return await self.get("/api/Account/GetCitizenById", {"Id": citizen_id}, headers={"Id": str(citizen_id)})

    async def my_city_my_idea(self, *, address: str, category: str, email: str, mobile: str, name: str, remark: str) -> Any:
        return await self.post_json("/api/SmartCitizen/MyCityMyIdea", {
            "Address": address, "Category": category, "EmailId": email,
            "MobileNo": mobile, "Name": name, "Remark": remark,
        })

    async def blood_donor_registration(self, *, address: str, age: int, bg_type: str, email: str, gender: str,
                                       last_bd_date: str, mobile: str, name: str, wallet_id: str) -> Any:
        return await self.post_json("/api/SmartCitizen/BloodDonorRegistration", {
            "BD_Address": address, "BD_Age": age, "BD_BGType": bg_type, "BD_Email_Id": email,
            "BD_Gender": gender, "BD_LastBD_Date": last_bd_date, "BD_Mobile_No": mobile,
            "BD_Name": name, "walletId": wallet_id,
        })

    async def get_blood_donor_details(self) -> Any:
        return await self.get("/api/SmartCitizen/GetBloodDonorDetails")

    async def send_blood_request_notification(self, *, blood_donor_id: int, user_id: int) -> Any:
        return await self.post_json("/api/Citizen/SendBloodRequestNotification", {
            "appId": self.app_id, "bloodDonorId": blood_donor_id, "userId": user_id,
        })

    async def get_toilet_location_details(self) -> Any:
        return await self.get("/api/SmartCitizen/GetToiletLocationDetails")

    async def toilet_feedback(self, *, feedback: str, toilet_id: int, wallet_id: str) -> Any:
        return await self.post_json("/api/SmartCitizen/ToiletFeedback", {
            "Feedback": feedback, "ToiletId": toilet_id, "WalletId": wallet_id,
        })

    async def get_city_info(self) -> Any:
        return await self.get("/api/KnowYourCity/GetCityInfo")

    async def get_how_to_reach(self) -> Any:
        return await self.get("/api/KnowYourCity/GetHowToReach")
