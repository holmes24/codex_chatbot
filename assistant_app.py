"""Citizen Assistant API and local chat screen. Run one worker for the in-memory session store."""
import math
import os
import re
import json
import secrets
import time
from pathlib import Path
from collections import Counter
from typing import Annotated
from fastapi import Depends, FastAPI, Header, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, ConfigDict, Field
from actions import begin, review, submit
from department import MODE, call, plain

ROOT = Path(__file__).resolve().parent
GUIDES = json.loads((ROOT / "guides.json").read_text(encoding="utf-8-sig"))
app = FastAPI(title="Citizen Assistant", version="1.0")
sessions = {}

class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid")

class Identity(StrictModel):
    citizen_id: int = Field(gt=0)
    wallet_id: str = Field(default="",max_length=120)

class Message(StrictModel):
    message: str = Field(min_length=1,max_length=1500)

class Answers(StrictModel):
    fields: dict[str,str]

class Confirmation(StrictModel):
    review_token: str = Field(min_length=1,max_length=80)

@app.middleware("http")
async def response_headers(request: Request, next_handler):
    if request.headers.get("content-length","").isdigit() and int(request.headers["content-length"]) > 3_000_000:
        return JSONResponse({"detail":"Request is too large."},status_code=413)
    response = await next_handler(request)
    response.headers["Cache-Control"] = "no-store"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["X-Content-Type-Options"] = "nosniff"
    return response

def create_session(citizen,wallet,profile):
    now = time.monotonic()
    for token in [k for k,v in sessions.items() if v["until"] <= now]:
        sessions.pop(token,None)
    if len(sessions) >= 2000: raise HTTPException(503,"Session limit reached.")
    token = secrets.token_urlsafe(32)
    sessions[token] = dict(until=now+1800,citizen=citizen,wallet=wallet,profile=profile,drafts={},activity=[])
    return {"token":token,"expires_in":1800,"mode":MODE}

def current(authorization: str = Header(default="")):
    scheme, _, key = authorization.partition(" ")
    s = sessions.get(key)
    if scheme.lower() != "bearer" or not s or s["until"] <= time.monotonic():
        raise HTTPException(401,"Open the assistant again to start a new session.")
    return s

@app.get("/")
def home(): return FileResponse(ROOT/"chat.html")

@app.get("/health")
def health(): return {"service":"citizen-assistant","mode":MODE}

@app.post("/api/demo")
async def demo():
    if MODE != "demo": raise HTTPException(404)
    p = (await call("Account/GetCitizenById", query={"Id":1}))["citizen"]
    return create_session(1,"DEMO-WALLET",p)

@app.post("/api/sessions")
async def exchange(body:Identity, authorization:str=Header(default="")):
    key = os.getenv("CITIZEN_GATEWAY_SECRET","")
    if len(key)<32 or not secrets.compare_digest(authorization.encode(),("Bearer "+key).encode()):
        raise HTTPException(401,"Trusted Citizen App backend required.")
    profile = (await call("Account/GetCitizenById",query={"Id":body.citizen_id})).get("citizen")
    if not isinstance(profile,dict) or not profile: raise HTTPException(404,"Citizen profile unavailable.")
    return create_session(body.citizen_id,body.wallet_id,profile)

@app.delete("/api/sessions/current")
async def logout(authorization:str=Header(default=""),s=Depends(current)):
    sessions.pop(authorization.partition(" ")[2],None)
    return {"closed":True}

STOP=set("how what can do i a an to me my the is am are of as for in on from please give show does you it and".split())
def tokens(text):
    return {w.rstrip("s") for w in re.findall(r"[a-z]+",text.lower()) if w not in STOP}

def guide(query):
    words = tokens(query)
    passages = [tokens(g["terms"]+" "+g["title"]) for g in GUIDES]
    counts = Counter(w for passage in passages for w in passage)
    scores = [sum(math.log(1+len(GUIDES)/counts[w]) for w in words & passage) for passage in passages]
    if not max(scores):
        return {"message":"I couldn’t find guidance for that question. Try “What services are available?” or ask about a specific Citizen App service."}
    g = GUIDES[scores.index(max(scores))]
    return {"message":g["answer"],"source":g["source"]}

def unavailable(subject, reason):
    return {"message":f"I can’t show {subject} in chat yet. {reason}","status":"unavailable"}

async def respond(q,s):
    text = q.lower().strip()
    has = lambda pattern: re.search(pattern,text) is not None
    if has(r"how (?:do i |can i |to )?reach|by (train|road|air)"):
        data=(await call("KnowYourCity/GetHowToReach")).get("howToReachData") or {}
        return {"message":"Travel guidance", "details":{k:plain(data.get(v)) for k,v in [("Road","byRoad"),("Train","byTrain"),("Air","byAir")] if data.get(v)}}
    if has(r"how (do|can|should|to)|how does|what is swm|what services|what are the services|information about|guide|what does|how do you") and not has(r"how (?:do|can) i (?:see|check|find) my (?:house|complaint|payment)"):
        return guide(text)
    if has(r"on duty|track.*(van|truck|vehicle)|garbage van|where.*(van|truck|vehicle)"):
        return unavailable("your vehicle’s location or duty status","The tracking sample contains no vehicles. The department still needs to confirm vehicle assignment and the tracking fields.")
    if has(r"(edit|reopen|re-open|change|update).*?(grievance|complaint)"):
        return unavailable("complaint changes","The department has not supplied the edit and reopen APIs or eligibility rules.")
    if has(r"(raise|file|submit|register|create|make|lodge|new).*?(complaint|grievance)|waste not collected|missed collection|report (a |an )?(issue|problem)"):
        return await begin(s,"grievance")
    if has(r"complaint|grievance"):
        return unavailable("your complaint status","Open Grievance Status in the Citizen App. The department still needs to confirm the status response format.")
    if has(r"(am i|my|already).*?(donor|registered.*blood)|request tracking|track.*blood"):
        return unavailable("your blood service status","The donor directory does not confirm your personal registration or request history.")
    if has(r"(become|register|sign up).*donor|donor registration"): return await begin(s,"register")
    if has(r"(request|need).*blood|blood request"): return await begin(s,"request")
    if has(r"donors?|blood group") and has(r"find|list|search|show|available|near"):
        rows=(await call("SmartCitizen/GetBloodDonorDetails")).get("bloodDonorDetails",[])
        group=re.search(r"\b(ab|a|b|o)[+-]",text)
        items=[f"{r.get('bD_Name','Donor')} · {r.get('bD_BGType','')} · {r.get('bD_District','')}" for r in rows if not group or r.get("bD_BGType")==group[0].upper()]
        return {"message":"Registered donors" if items else "No matching donors were returned.","items":items}
    if has(r"toilet.*(feedback|review|rate)|(feedback|review|rate).*toilet"): return await begin(s,"feedback")
    if has(r"toilet|washroom") and has(r"find|near|locat|show|list|where"):
        rows=(await call("SmartCitizen/GetToiletLocationDetails")).get("toiletLocDetails",[])
        return {"message":"Public toilets" if rows else "No facilities were returned.","items":[f"{r.get('toiletName','Toilet')} · {r.get('toiletAddress','')}" for r in rows]}
    if has(r"(submit|share|send|have|give|suggest).*idea|my city my idea|send a suggestion"): return await begin(s,"idea")
    if has(r"payment|receipt|my charges|my bill"): return unavailable("your SWM payment records","Use SWM User Charges or SWM Payment History in the Citizen App.")
    if has(r"collection history|collect.*today|last collection|today.*collect"): return unavailable("your collection record","The house collection API has not been supplied.")
    if has(r"notification|alerts?"): return unavailable("your municipal alerts","A citizen notifications feed has not been supplied.")
    if has(r"summary|activity|recent actions"):
        return {"message":"Actions confirmed during this chat session." if s["activity"] else "You haven’t confirmed any actions in this session.","items":s["activity"][-10:]}
    if has(r"\b(my house|house id|my ward|my address|my profile|my details)\b") and not has(r"register|registration|how to"):
        p=s["profile"]
        return {"message":"Your registered house details","details":{label:p[k] for label,k in [("House ID","houseId"),("Name","name"),("Ward","wardName"),("Area","areaName"),("Address","address")] if p.get(k)}}
    if has(r"about (my |the )?city|city info|tourism|heritage|my city$"):
        rows=(await call("KnowYourCity/GetCityInfo")).get("cityInfoDetails",[])
        return {"message":"City information","items":[plain(r.get("title"))+" · "+plain(r.get("cityinfo")) for r in rows]}
    if text in ("hi","hello","hey","namaskar"):
        return {"message":"Hello! What would you like help with today?"}
    return guide(text)

@app.post("/api/chat")
async def chat(body:Message,s=Depends(current)):
    return {"mode":MODE,**await respond(body.message,s)}

def draft_for(s,key):
    d=s["drafts"].get(key)
    if d is None: raise HTTPException(404,"This form has expired. Start a new one.")
    if d.get("used"): raise HTTPException(409,"This request has already been confirmed.")
    return d

@app.post("/api/drafts/{key}/review")
async def review_form(key:str,body:Answers,s=Depends(current)):
    return review(draft_for(s,key),body.fields)

@app.post("/api/drafts/{key}/confirm")
async def confirm_form(key:str,body:Confirmation,s=Depends(current)):
    d=s["drafts"].get(key)
    if not d or not secrets.compare_digest(body.review_token.encode(), d.get("review_token","").encode()):
        raise HTTPException(409,"Review the current details first.")
    if "receipt" in d: return d["receipt"]
    if d.get("used"): raise HTTPException(409,"The request was already sent. Check its status in the Citizen App.")
    d["used"]=True
    try: d["receipt"]=await submit(s,d)
    finally: d.pop("values",None)
    return d["receipt"]

@app.delete("/api/drafts/{key}")
async def cancel_form(key:str,s=Depends(current)):
    draft_for(s,key)
    s["drafts"].pop(key)
    return {"message":"Request cancelled."}
