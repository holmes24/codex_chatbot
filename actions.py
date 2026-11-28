import base64
import binascii
import secrets
from datetime import date
from fastapi import HTTPException
from department import APP_ID, MODE, call

GROUPS = ["A+", "A-", "B+", "B-", "O+", "O-", "AB+", "AB-"]
TITLES = {"grievance": "Raise a cleanliness complaint", "idea": "Submit a city idea",
          "feedback": "Give toilet feedback", "register": "Register as a blood donor",
          "request": "Send a blood request"}

def field(key, label, kind="text", options=None, required=True):
    return dict(key=key, label=label, kind=kind, options=options or [], required=required)

def choices(rows, id_key, label):
    return [{"value": str(r[id_key]), "label": label(r)} for r in rows if r.get(id_key) is not None]

async def begin(session, action):
    p = session["profile"]
    if action in ("register", "feedback") and not session["wallet"]:
        return {"message": "Link your wallet in the Citizen App before using this service."}
    if action == "grievance":
        cats = (await call("ULB/GetGrievanceTypeListNew")).get("grievanceTypeList", [])
        issues = [i for c in cats for i in c.get("issues", [])]
        districts = (await call("ULB/GetDistrictList")).get("districtList", [])
        fields = [field("issue", "Complaint type", "select", choices(issues, "issueId", lambda r:r["issueNameEn"])),
                  field("district", "District", "select", choices(districts, "disid", lambda r:r["districtName"])),
                  field("description", "Describe the issue"), field("address", "Complaint location"),
                  field("landmark","Nearby landmark",required=False), field("photo", "Photo (JPEG, up to 2 MB)", "file")]
    elif action == "feedback":
        toilets = (await call("SmartCitizen/GetToiletLocationDetails")).get("toiletLocDetails", [])
        fields = [field("toilet","Toilet","select",choices(toilets,"toiletId",lambda r:r["toiletName"])), field("feedback","Your feedback")]
    elif action == "register":
        fields = [field("age","Age","number"), field("gender","Gender"), field("group","Blood group","select",[dict(value=g,label=g) for g in GROUPS]),
                  field("last","Last donation date","date",required=False)]
    elif action == "request":
        rows = (await call("SmartCitizen/GetBloodDonorDetails")).get("bloodDonorDetails", [])
        fields = [field("donor","Choose a donor","select",choices(rows,"bdR_Id",lambda r:f"{r.get('bD_Name','Donor')} ({r.get('bD_BGType','')})"))]
    else:
        fields = [field("idea","Your suggestion")]
    if any(f["kind"] == "select" and not f["options"] for f in fields):
        return {"message": "The department returned no available options for this request."}
    if len(session["drafts"]) >= 12:
        session["drafts"].pop(next(iter(session["drafts"])))
    draft_id = secrets.token_urlsafe(18)
    session["drafts"][draft_id] = {"action":action, "fields":fields}
    return {"message": TITLES[action], "draft":{"id":draft_id,"fields":fields,"defaults":{"address":p.get("address","")}}}

def review(draft, supplied):
    data = {}
    summary = {}
    for f in draft["fields"]:
        value = str(supplied.get(f["key"], "")).strip()
        if not value and f["required"]:
            raise HTTPException(422, f"Enter {f['label']}.")
        shown = value
        if f["kind"] == "file":
            try:
                photo = base64.b64decode(value, validate=True)
            except (ValueError, binascii.Error):
                photo = b""
            if not photo.startswith(b"\xff\xd8\xff") or len(photo) > 2*1024*1024:
                raise HTTPException(422, "Attach a JPEG photo of up to 2 MB.")
            value, shown = photo, "JPEG attached"
        elif len(value) > 1500:
            raise HTTPException(422, f"Shorten {f['label']}.")
        elif f["kind"] == "select":
            allowed = {o["value"]:o["label"] for o in f["options"]}
            if value not in allowed:
                raise HTTPException(422, "Select an option from the list.")
            shown = allowed[value]
        elif f["key"] == "age" and (not value.isascii() or not value.isdigit() or not 1 <= int(value) <= 120):
            raise HTTPException(422, "Enter a valid age.")
        elif f["kind"] == "date" and value:
            try:
                if date.fromisoformat(value) > date.today(): raise ValueError()
            except ValueError:
                raise HTTPException(422, "Enter a valid past or current donation date.")
        data[f["key"]] = value
        summary[f["label"]] = shown
    draft["values"] = data
    draft["review_token"] = secrets.token_urlsafe(18)
    return {"message":"Review your details and confirm to submit.", "details":summary, "review_token":draft["review_token"]}

async def submit(s, draft):
    k, v, p = draft["action"], draft["values"], s["profile"]
    if k == "grievance":
        names = (p.get("name") or "").split()
        form = dict(AppId=APP_ID, DistrictId=v["district"], FirstName=names[0] if names else "",
                    MiddleName=" ".join(names[1:-1]), LastName=names[-1] if len(names)>1 else "",
                    MobileNo=p.get("mobile"), ComplaintTypeId=v["issue"], Description=v["description"],
                    Address=v["address"], HouseId=p.get("houseId"), Landmark=v["landmark"], EmailId=p.get("email"),
                    WardName=p.get("wardName"), ZoneName=p.get("zoneName"), Pincode="", Salutation="", ZoneId="", WardId="")
        parts = {key:(None,str(val or "")) for key,val in form.items()}
        parts["imageFile"] = ("complaint.jpg", v["photo"], "image/jpeg")
        result = await call("Grievance/submit", multipart=parts)
        ref = "DEMO-" + secrets.token_hex(3).upper() if MODE=="demo" else (result.get("data") or {}).get("complaintNo")
        details = {"Complaint number":ref} if ref else {}
    else:
        if k == "idea":
            path, body = "SmartCitizen/MyCityMyIdea", dict(Address=p.get("address"),Category="Citizen Feedback",EmailId=p.get("email"),MobileNo=p.get("mobile"),Name=p.get("name"),Remark=v["idea"])
        elif k == "feedback":
            path, body = "SmartCitizen/ToiletFeedback", dict(Feedback=v["feedback"],ToiletId=int(v["toilet"]),WalletId=s["wallet"])
        elif k == "register":
            path, body = "SmartCitizen/BloodDonorRegistration", dict(BD_Address=p.get("address"),BD_Age=int(v["age"]),BD_BGType=v["group"],BD_Email_Id=p.get("email"),BD_Gender=v["gender"],BD_LastBD_Date=v["last"],BD_Mobile_No=p.get("mobile"),BD_Name=p.get("name"),walletId=s["wallet"])
        else:
            path, body = "Citizen/SendBloodRequestNotification", dict(appId=APP_ID,bloodDonorId=int(v["donor"]),userId=s["citizen"])
        await call(path,payload=body)
        details = {}
    result = {"message": ("Demo completed" if MODE=="demo" else "Department confirmed submission") + " · " + TITLES[k], "details":details}
    s["activity"].append(result["message"] + (f" ({details['Complaint number']})" if details else ""))
    return result
