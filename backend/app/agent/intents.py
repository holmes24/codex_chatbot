"""Rule-based intent classification (English, Bengali, Hindi, romanized) and argument extraction.

Used as the primary router when no LLM is configured and as a fallback if the LLM call fails.
Order of rules matters: specific actions before generic lookups.
"""
from __future__ import annotations

import re

from app.tools.engine import normalize_blood_group

INTENTS = [
    "GENERAL_INFORMATION", "HOUSE_DETAILS", "HOUSE_REGISTRATION", "CHECK_MY_COMPLAINTS", "CHECK_GRIEVANCE_STATUS",
    "REGISTER_GRIEVANCE", "EDIT_GRIEVANCE", "REOPEN_GRIEVANCE", "GARBAGE_COLLECTION_STATUS", "COLLECTION_HISTORY",
    "GARBAGE_VAN_TRACKING", "VEHICLE_DUTY_STATUS", "PAYMENT_STATUS", "PAYMENT_HISTORY", "MY_NOTIFICATIONS",
    "BLOOD_DONOR_INFORMATION", "BLOOD_DONOR_REGISTRATION", "BLOOD_DONOR_SEARCH", "BLOOD_REQUEST", "TOILET_LOCATOR",
    "TOILET_FEEDBACK", "CITY_INFORMATION", "MY_CITY_IDEA", "PERSONAL_ACTIVITY_SUMMARY", "UNKNOWN",
]

COMPLAINT = r"(complaint|grievance|অভিযোগ|शिकायत|shikayat|obhijog)"
HOWTO = re.compile(r"^\s*(how (do|can|to|does|should)|what (is|are) (the )?(?!my)|what does|explain)|কিভাবে|কীভাবে|কী ভাবে|কেমন করে|कैसे|किस तरह|kaise|kivabe|ki kore", re.I)

RULES: list[tuple[str, str]] = [
    ("CITY_INFORMATION", r"how (to|do i|can i) reach|by (road|train|air)|কীভাবে পৌঁছ|কিভাবে পৌঁছ|कैसे पहुँच|कैसे पहुंच"),
    ("REOPEN_GRIEVANCE", r"re-?open|আবার খুল|পুনরায় খুল|दोबारा खोल|फिर से खोल"),
    ("EDIT_GRIEVANCE", rf"(edit|update|change|modify|correct|সম্পাদনা|बदल|संपादित).*{COMPLAINT}|{COMPLAINT}.*(edit|update|change|modify|সম্পাদনা|संपादित)"),
    ("BLOOD_REQUEST", r"request.*(blood|donor)|need (blood|a donor)|(blood|donor).*request|রক্ত (চাই|দরকার|প্রয়োজন)|खून (चाहिए|की ज़रूरत)|रक्त (चाहिए|की आवश्यकता)"),
    ("BLOOD_DONOR_REGISTRATION", r"(register\b|become|sign ?up|enrol).*(blood )?donor|রক্তদাতা হিসেবে|রক্তদাতা নিবন্ধন|रक्तदाता.*(पंजीकरण|बनना)|donor registration"),
    ("BLOOD_DONOR_SEARCH", r"(find|search|show|list|any|available).*donors?|donors?.*(group|\b(ab|a|b|o)\s*[+-])|\b(ab|a|b|o)\s*(\+|-|positive|negative)\s*(blood|donor)|রক্তদাতা খুঁজ|रक्तदाता (खोज|ढूँढ|दिखा)"),
    ("TOILET_FEEDBACK", r"(feedback|rate|rating|review).*(toilet|washroom)|(toilet|washroom|শৌচালয়|शौचालय).*(feedback|rate|rating|মতামত|प्रतिक्रिया)"),
    ("REGISTER_GRIEVANCE", rf"(register|raise|file|lodge|submit|make|new|report|create).*{COMPLAINT}|"
                           r"not (been )?collected for|(hasn'?t|has not|have not|haven'?t) been collected|no one came|not picked up|"
                           r"overflow|choked|clogged|blocked|dumping|dumped|burning|not (been )?(cleaned|swept)|dead animal|missed collection|"
                           r"demand(ed|ing)? (for )?tips?|misbehav|"
                           r"অভিযোগ (করতে|জানাতে|দায়ের|করব|জানাব)|ময়লা (নেয়নি|নিচ্ছে না)|शिकायत (दर्ज|करनी|करना|करें)|कचरा नहीं उठा"),
    ("GARBAGE_COLLECTION_STATUS", r"(collected|collection|pick(ed)? ?up).*(today|aaj|আজ)|(today|aaj|আজ).*(collect|pick|সংগ্রহ|ময়লা|কচরা)|আজ.*(সংগ্রহ|ময়লা)|आज.*(कचरा|उठा|संग्रह)|collection status"),
    ("COLLECTION_HISTORY", r"collection history|last collection|(when|last).*(collected|collection)|history of (my )?collection|সংগ্রহের ইতিহাস|শেষ সংগ্রহ|संग्रह (इतिहास|का इतिहास)|आखिरी संग्रह"),
    ("VEHICLE_DUTY_STATUS", r"on duty|duty status|ডিউটি|ड्यूटी"),
    ("GARBAGE_VAN_TRACKING", r"(where|track|locate|location).*(van|vehicle|truck|gaadi|gari)|(van|vehicle|truck).*(where|location|eta|coming)|garbage van|গাড়ি|गाड़ी|गाडी"),
    ("CHECK_GRIEVANCE_STATUS", rf"status.*{COMPLAINT}|{COMPLAINT}.*status|track.*{COMPLAINT}|\b[A-Z]{{3,}}[-A-Z0-9]*\d{{4,}}\b|অবস্থা|स्थिति"),
    ("PAYMENT_HISTORY", r"payment history|past payments?|receipts?|transactions?|paid (bills|history)|পেমেন্টের ইতিহাস|भुगतान (इतिहास|का इतिहास)"),
    ("PAYMENT_STATUS", r"payment|\bbills?\b|charges?|\bdues?\b|\bpay\b|outstanding|বিল|পেমেন্ট|বকেয়া|भुगतान|बिल|शुल्क|बकाया"),
    ("MY_NOTIFICATIONS", r"notification|alerts?|updates? for me|বিজ্ঞপ্তি|সূচনা|सूचना|नोटिफिकेशन"),
    ("PERSONAL_ACTIVITY_SUMMARY", r"activit|summary|summari[sz]e|pending (services|actions|items)|what.*pending|সারাংশ|কার্যকলাপ|सारांश|गतिविधि"),
    ("CHECK_MY_COMPLAINTS", rf"{COMPLAINT}s?"),
    ("TOILET_LOCATOR", r"toilet|washroom|restroom|lavatory|শৌচালয়|শৌচাগার|शौचालय"),
    ("MY_CITY_IDEA", r"\bidea\b|suggest(ion)?|আইডিয়া|পরামর্শ|सुझाव|विचार"),
    ("CITY_INFORMATION", r"heritage|tourism|tourist|culture|\bfood\b|nature|attraction|about (the |my )?city|my city|city info|শহর|शहर"),
    ("HOUSE_REGISTRATION", r"(register|registration|add).*(house|home)|\bqr\b"),
    ("HOUSE_DETAILS", r"house|home|house id|profile|my details|\bward\b|\bulb\b|registered details|বাড়ি|প্রোফাইল|घर|प्रोफाइल|प्रोफ़ाइल"),
    ("BLOOD_DONOR_INFORMATION", r"blood|donor|রক্ত|रक्त|खून"),
]

INTENT_TOOL = {
    "HOUSE_DETAILS": "get_my_profile", "CHECK_MY_COMPLAINTS": "check_my_grievances", "CHECK_GRIEVANCE_STATUS": "check_my_grievances",
    "REGISTER_GRIEVANCE": "prepare_grievance", "GARBAGE_VAN_TRACKING": "track_garbage_vehicle", "VEHICLE_DUTY_STATUS": "track_garbage_vehicle",
    "BLOOD_DONOR_SEARCH": "search_blood_donors", "BLOOD_DONOR_REGISTRATION": "prepare_blood_donor_registration",
    "BLOOD_REQUEST": "prepare_blood_request", "TOILET_LOCATOR": "find_toilets", "TOILET_FEEDBACK": "prepare_toilet_feedback",
    "CITY_INFORMATION": "get_city_info", "MY_CITY_IDEA": "prepare_city_idea",
    "GENERAL_INFORMATION": "search_knowledge", "HOUSE_REGISTRATION": "search_knowledge", "BLOOD_DONOR_INFORMATION": "search_knowledge",
    # No API supplied for these -> the bot says so honestly
    "GARBAGE_COLLECTION_STATUS": "not_available", "COLLECTION_HISTORY": "not_available", "PAYMENT_STATUS": "not_available",
    "PAYMENT_HISTORY": "not_available", "MY_NOTIFICATIONS": "not_available", "EDIT_GRIEVANCE": "not_available",
    "REOPEN_GRIEVANCE": "not_available", "PERSONAL_ACTIVITY_SUMMARY": "not_available",
}
NOT_AVAILABLE_TOPIC = {
    "GARBAGE_COLLECTION_STATUS": "collection", "COLLECTION_HISTORY": "collection", "PAYMENT_STATUS": "payments",
    "PAYMENT_HISTORY": "payments", "MY_NOTIFICATIONS": "notifications", "EDIT_GRIEVANCE": "grievance_edit",
    "REOPEN_GRIEVANCE": "grievance_edit", "PERSONAL_ACTIVITY_SUMMARY": "",
}
TOOL_INTENT = {
    "get_my_profile": "HOUSE_DETAILS", "check_my_grievances": "CHECK_MY_COMPLAINTS", "prepare_grievance": "REGISTER_GRIEVANCE",
    "track_garbage_vehicle": "GARBAGE_VAN_TRACKING", "search_blood_donors": "BLOOD_DONOR_SEARCH",
    "prepare_blood_donor_registration": "BLOOD_DONOR_REGISTRATION", "prepare_blood_request": "BLOOD_REQUEST",
    "find_toilets": "TOILET_LOCATOR", "prepare_toilet_feedback": "TOILET_FEEDBACK", "get_city_info": "CITY_INFORMATION",
    "get_how_to_reach": "CITY_INFORMATION", "prepare_city_idea": "MY_CITY_IDEA", "search_knowledge": "GENERAL_INFORMATION",
    "not_available": "UNKNOWN",
}

RAG_CATEGORY = {"HOUSE_REGISTRATION": "house", "BLOOD_DONOR_INFORMATION": "blood"}


def classify(message: str) -> str:
    text = message.strip()
    low = text.lower()
    if re.search(RULES[0][1], low):
        return "CITY_INFORMATION"
    has_complaint_no = re.search(r"\b[A-Z]{3,}[-A-Z0-9]*\d{4,}\b", text)
    personal_what = re.match(r"^\s*what\b", low) and re.search(r"\bmy\b|\bmine\b", low)  # "what is the status of my complaint"
    if HOWTO.search(low) and not has_complaint_no and not personal_what:
        if re.search(r"(register|registration).*(house|home)|\bqr\b|বাড়ি.*নিবন্ধন|घर.*पंजीकरण", low):
            return "HOUSE_REGISTRATION"
        if re.search(r"blood|donor|রক্ত|रक्त", low):
            return "BLOOD_DONOR_INFORMATION"
        return "GENERAL_INFORMATION"
    for intent, pattern in RULES[1:]:
        if re.search(pattern, text if intent == "CHECK_GRIEVANCE_STATUS" else low, re.I):
            return intent
    return "GENERAL_INFORMATION"


def extract_args(intent: str, message: str) -> dict:
    low = message.lower()
    args: dict = {}
    m = re.search(r"\b([A-Z]{3,}[-A-Z0-9]*\d{4,}[-0-9]*)\b", message)
    if m:
        args["complaint_no"] = m.group(1)
    if intent == "REGISTER_GRIEVANCE":
        args["issue_hint"] = message
        args["description"] = message
    elif intent in ("EDIT_GRIEVANCE",):
        pass
    elif intent == "REOPEN_GRIEVANCE":
        reason = re.sub(r".*?(because|as|since)\s+", "", message, flags=re.I) if re.search(r"because|since|\bas\b", low) else ""
        args["reason"] = reason
    elif intent == "CHECK_MY_COMPLAINTS":
        if re.search(r"\bopen\b|খোলা|खुली", low):
            args["status"] = "open"
        for st in ("pending", "processing", "resolved", "rejected"):
            if st in low:
                args["status"] = st
    elif intent in ("BLOOD_DONOR_SEARCH", "BLOOD_REQUEST", "BLOOD_DONOR_REGISTRATION"):
        bg = normalize_blood_group(message)
        if bg:
            args["blood_group"] = bg
    elif intent == "TOILET_FEEDBACK":
        for r in ("good", "average", "moderate", "poor"):
            if r in low:
                args["rating"] = r.capitalize()
    elif intent == "TOILET_LOCATOR":
        m2 = re.search(r"(?:near|in|at)\s+([\w\s]+)$", low)
        if m2 and "me" not in m2.group(1).split():
            args["query"] = m2.group(1).strip()
    elif intent == "CITY_INFORMATION":
        for topic in ("heritage", "tourism", "culture", "food", "nature"):
            if topic in low:
                args["topic"] = topic
    elif intent == "MY_CITY_IDEA":
        args["remark"] = re.sub(r"^(i have an idea|my idea|idea|suggestion)\s*[:\-]?\s*", "", message, flags=re.I) if len(message) > 25 else ""
    if intent in NOT_AVAILABLE_TOPIC:
        args["topic"] = NOT_AVAILABLE_TOPIC[intent]
    if INTENT_TOOL.get(intent) == "search_knowledge":
        args["query"] = message
        if intent in RAG_CATEGORY:
            args["category"] = RAG_CATEGORY[intent]
    return args


def tool_for(intent: str, message: str) -> str | None:
    if intent == "CITY_INFORMATION" and re.search(r"reach|road|train|air|পৌঁছ|पहुँच|पहुंच", message.lower()):
        return "get_how_to_reach"
    return INTENT_TOOL.get(intent)
