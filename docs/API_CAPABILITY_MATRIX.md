# Department endpoints used by the chatbot

Source: `West_Bengal_Citizen_API_Integration_Documentation.docx`. Clients: `backend/app/integrations/department.py`.
Mock used for testing: `backend/mock_department/main.py` (same paths, the document's sample responses).

| Chatbot capability | Endpoint | Team test status |
|---|---|---|
| Garbage van tracking | GET `/api/Citizen/Get/AllCurrentUser?AppId=1` (Reward) | Ran OK, but the captured `data` was empty; tracking format unconfirmed |
| Complaint categories (for the complaint form) | GET `/api/ULB/GetGrievanceTypeListNew` (Grievance) | Sample shows category 1 only |
| District / zone (complaint form) | GET `/api/ULB/GetDistrictList`, GET `/api/ULB/GetZoneList?appid=1` | - |
| ULB list | GET `/api/ULB/GetULBList?disid=` | - (client implemented, not needed by the chat yet) |
| Citizen details / session start | GET `/api/Account/GetCitizenById?Id=` (Reward) | - |
| Register complaint (with photo) | POST `/api/Grievance/submit` multipart | Tested by team |
| My complaint status | GET `/api/Grievance/checkGrievanceStatusByMobileNo?mobileNo=` | 200 OK, **response body not captured**; the chatbot shows fields as returned |
| My City My Idea | POST `/api/SmartCitizen/MyCityMyIdea` | Tested by team |
| Blood donor registration | POST `/api/SmartCitizen/BloodDonorRegistration` | - |
| Find blood donors | GET `/api/SmartCitizen/GetBloodDonorDetails` | - (only name/age/gender/group shown; contact details never leave the backend) |
| Blood request | POST `/api/Citizen/SendBloodRequestNotification` | Tested by team |
| Toilet locator | GET `/api/SmartCitizen/GetToiletLocationDetails` | Tested by team |
| Toilet feedback | POST `/api/SmartCitizen/ToiletFeedback` | Tested by team |
| City information | GET `/api/KnowYourCity/GetCityInfo` | Tested by team |
| How to reach | GET `/api/KnowYourCity/GetHowToReach` | Tested by team |

## Real-server status (checked 28 Nov 2026)
Every endpoint replies `401 "API Key was not provided"`. The key and its header name are not in the documentation.

## Questions the chatbot declines (no endpoint supplied)
Payments/SWM charges, collection status and history, notifications, editing or reopening complaints, bulk waste requests,
house registration. The bot says these are not connected yet.
