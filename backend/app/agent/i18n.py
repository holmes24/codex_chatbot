"""Language detection and response templates (English, Bengali, Hindi).

Templates are used by the rule-based orchestrator (no OPENAI_API_KEY) and for system messages.
Names, IDs and numbers are inserted unchanged.
"""
from __future__ import annotations

import re

SUPPORTED = ("en", "bn", "hi")
_BN = re.compile(r"[ঀ-৿]")
_HI = re.compile(r"[ऀ-ॿ]")
_ROMAN_HI = re.compile(r"\b(mera|meri|mere|kya|kab|kahan|kaha|hai|nahi|kaise|kitna|shikayat|gaadi|kachra)\b", re.I)
_ROMAN_BN = re.compile(r"\b(amar|amake|kothay|hoyeche|hoyni|koto|kobe|ache|nei|kemon|gari|moyla|obhijog)\b", re.I)


def detect_language(text: str) -> str:
    bn, hi = len(_BN.findall(text)), len(_HI.findall(text))
    if bn or hi:
        return "bn" if bn >= hi else "hi"
    if _ROMAN_BN.search(text):
        return "bn"
    if _ROMAN_HI.search(text):
        return "hi"
    return "en"


LANGUAGE_NAMES = {"en": "English", "bn": "Bengali (বাংলা)", "hi": "Hindi (हिन्दी)"}

T: dict[str, dict[str, str]] = {
    "profile": {
        "en": "Here are your registered house and profile details.",
        "bn": "এখানে আপনার নিবন্ধিত বাড়ি ও প্রোফাইলের বিবরণ রয়েছে।",
        "hi": "यह रहे आपके पंजीकृत घर और प्रोफ़ाइल का विवरण।"},
    "complaints": {
        "en": "You have {open} open complaint(s) out of {total}.",
        "bn": "আপনার মোট {total}টি অভিযোগের মধ্যে {open}টি খোলা আছে।",
        "hi": "आपकी कुल {total} शिकायतों में से {open} खुली हैं।"},
    "complaints_none": {
        "en": "I could not find any complaints registered with your mobile number.",
        "bn": "আপনার মোবাইল নম্বরে কোনো অভিযোগ পাওয়া যায়নি।",
        "hi": "आपके मोबाइल नंबर पर कोई शिकायत नहीं मिली।"},
    "complaints_raw": {
        "en": "The department returned your grievance status. Its response format is not yet confirmed, so I am showing it as received.",
        "bn": "বিভাগ আপনার অভিযোগের অবস্থা পাঠিয়েছে। উত্তরের কাঠামো এখনও নিশ্চিত নয়, তাই যেমন পাওয়া গেছে তেমনই দেখাচ্ছি।",
        "hi": "विभाग ने आपकी शिकायत की स्थिति भेजी है। इसका प्रारूप अभी पुष्ट नहीं है, इसलिए जैसा मिला वैसा दिखा रहा हूँ।"},
    "complaints_found": {
        "en": "I found {n} complaint record(s) for your registered mobile number.",
        "bn": "আপনার নিবন্ধিত মোবাইল নম্বরে {n}টি অভিযোগ পাওয়া গেছে।",
        "hi": "आपके पंजीकृत मोबाइल नंबर पर {n} शिकायतें मिलीं।"},
    "vehicle_none": {
        "en": "The garbage van tracking service returned no vehicle data right now. Please try again later.",
        "bn": "ময়লার গাড়ি ট্র্যাকিং পরিষেবা এই মুহূর্তে কোনো গাড়ির তথ্য দেয়নি। পরে আবার চেষ্টা করুন।",
        "hi": "कचरा गाड़ी ट्रैकिंग सेवा ने अभी कोई वाहन डेटा नहीं दिया। कृपया बाद में पुनः प्रयास करें।"},
    "not_provided": {
        "en": "Sorry, I can't check {topic} yet - this service is not connected to the chatbot. You can use the Citizen App screen for it.",
        "bn": "দুঃখিত, আমি এখনও {topic} দেখতে পারি না - এই পরিষেবাটি চ্যাটবটে যুক্ত নয়। Citizen App-এর স্ক্রিন ব্যবহার করুন।",
        "hi": "क्षमा करें, मैं अभी {topic} नहीं देख सकता - यह सेवा चैटबॉट से जुड़ी नहीं है। कृपया Citizen App की स्क्रीन का उपयोग करें।"},
    "complaint_one": {
        "en": "Complaint {no} is currently {status}.",
        "bn": "অভিযোগ {no} বর্তমানে {status} অবস্থায় আছে।",
        "hi": "शिकायत {no} की वर्तमान स्थिति: {status}।"},
    "grievance_draft": {
        "en": "I've prepared a complaint draft{issue}. Please check the details, add a photo, and press Confirm to submit. Nothing is sent until you confirm.",
        "bn": "আমি একটি অভিযোগের খসড়া তৈরি করেছি{issue}। বিবরণ যাচাই করুন, ছবি যোগ করুন এবং জমা দিতে Confirm চাপুন। আপনি নিশ্চিত না করা পর্যন্ত কিছুই পাঠানো হবে না।",
        "hi": "मैंने शिकायत का मसौदा तैयार किया है{issue}। विवरण जाँचें, फ़ोटो जोड़ें और जमा करने के लिए Confirm दबाएँ। आपकी पुष्टि के बिना कुछ नहीं भेजा जाएगा।"},
    "edit_draft": {
        "en": "You can edit complaint {no}. Update the details and press Confirm.",
        "bn": "আপনি অভিযোগ {no} সম্পাদনা করতে পারেন। বিবরণ আপডেট করে Confirm চাপুন।",
        "hi": "आप शिकायत {no} संपादित कर सकते हैं। विवरण अपडेट करके Confirm दबाएँ।"},
    "reopen_draft": {
        "en": "Complaint {no} can be reopened. Tell us why and press Confirm.",
        "bn": "অভিযোগ {no} আবার খোলা যাবে। কারণ লিখে Confirm চাপুন।",
        "hi": "शिकायत {no} फिर से खोली जा सकती है। कारण लिखकर Confirm दबाएँ।"},
    "pick_complaint": {
        "en": "Which complaint do you mean? Please mention the complaint number. Eligible complaints are listed below.",
        "bn": "কোন অভিযোগটি? অনুগ্রহ করে অভিযোগ নম্বর উল্লেখ করুন। যোগ্য অভিযোগগুলি নিচে দেওয়া হল।",
        "hi": "कौन सी शिकायत? कृपया शिकायत संख्या बताएँ। योग्य शिकायतें नीचे दी गई हैं।"},
    "collection_collected": {
        "en": "Yes, your house ({house}) was collected today at {time}.",
        "bn": "হ্যাঁ, আজ {time}-এ আপনার বাড়ি ({house}) থেকে বর্জ্য সংগ্রহ করা হয়েছে।",
        "hi": "हाँ, आज {time} बजे आपके घर ({house}) से कचरा उठाया गया।"},
    "collection_missed": {
        "en": "No collection has been recorded for your house ({house}) today yet. If it was missed, I can help you raise a complaint.",
        "bn": "আজ আপনার বাড়ি ({house}) থেকে এখনও কোনো সংগ্রহ নথিভুক্ত হয়নি। বাদ পড়লে আমি অভিযোগ জানাতে সাহায্য করতে পারি।",
        "hi": "आज आपके घर ({house}) से अभी तक कोई संग्रह दर्ज नहीं हुआ है। छूट गया हो तो मैं शिकायत दर्ज करने में मदद कर सकता हूँ।"},
    "collection_history": {
        "en": "In the last {days} days your house was collected on {done} day(s) and missed on {missed}. Last collection: {last}.",
        "bn": "গত {days} দিনে {done} দিন সংগ্রহ হয়েছে এবং {missed} দিন বাদ পড়েছে। শেষ সংগ্রহ: {last}।",
        "hi": "पिछले {days} दिनों में {done} दिन कचरा उठाया गया और {missed} दिन छूटा। अंतिम संग्रह: {last}।"},
    "vehicle": {
        "en": "Your garbage vehicle {vehicle} is {duty}. Next stop: {next}, about {eta} min away.",
        "bn": "আপনার বর্জ্য সংগ্রহের গাড়ি {vehicle} {duty}। পরের স্টপ: {next}, প্রায় {eta} মিনিট দূরে।",
        "hi": "आपकी कचरा गाड़ी {vehicle} {duty} है। अगला पड़ाव: {next}, लगभग {eta} मिनट दूर।"},
    "on_duty": {"en": "on duty", "bn": "ডিউটিতে আছে", "hi": "ड्यूटी पर"},
    "off_duty": {"en": "not on duty", "bn": "ডিউটিতে নেই", "hi": "ड्यूटी पर नहीं"},
    "vehicle_raw": {
        "en": "The tracking API returned vehicle data. Its structure is not yet confirmed by the department, so it is shown as received.",
        "bn": "ট্র্যাকিং API গাড়ির তথ্য দিয়েছে। কাঠামো এখনও নিশ্চিত নয়, তাই যেমন পাওয়া গেছে তেমনই দেখানো হল।",
        "hi": "ट्रैकिंग API ने वाहन डेटा दिया है। इसका ढाँचा अभी पुष्ट नहीं है, इसलिए जैसा मिला वैसा दिखाया गया है।"},
    "payment_pending": {
        "en": "You have {count} pending bill(s) totalling Rs {amount}.",
        "bn": "আপনার {count}টি বকেয়া বিল আছে, মোট Rs {amount}।",
        "hi": "आपके {count} बकाया बिल हैं, कुल Rs {amount}।"},
    "payment_clear": {
        "en": "All caught up! You have no outstanding SWM bills.",
        "bn": "সব পরিশোধিত! আপনার কোনো বকেয়া SWM বিল নেই।",
        "hi": "सब चुकता! आपका कोई बकाया SWM बिल नहीं है।"},
    "payment_history": {
        "en": "Here is your SWM payment history: {count} payment(s) totalling Rs {amount}.",
        "bn": "এখানে আপনার SWM পেমেন্টের ইতিহাস: {count}টি পেমেন্ট, মোট Rs {amount}।",
        "hi": "यह रहा आपका SWM भुगतान इतिहास: {count} भुगतान, कुल Rs {amount}।"},
    "notifications": {
        "en": "You have {unread} unread notification(s).",
        "bn": "আপনার {unread}টি অপঠিত বিজ্ঞপ্তি আছে।",
        "hi": "आपकी {unread} अपठित सूचनाएँ हैं।"},
    "toilets": {
        "en": "I found {count} public toilet(s).",
        "bn": "আমি {count}টি পাবলিক শৌচালয় পেয়েছি।",
        "hi": "मुझे {count} सार्वजनिक शौचालय मिले।"},
    "toilets_none": {
        "en": "I could not find a matching public toilet.",
        "bn": "মিলে যায় এমন কোনো পাবলিক শৌচালয় পাওয়া যায়নি।",
        "hi": "मेल खाता कोई सार्वजनिक शौचालय नहीं मिला।"},
    "toilet_feedback_form": {
        "en": "Choose the toilet and your rating, then press Confirm to send feedback.",
        "bn": "শৌচালয় ও রেটিং বেছে নিয়ে মতামত পাঠাতে Confirm চাপুন।",
        "hi": "शौचालय और रेटिंग चुनें, फिर प्रतिक्रिया भेजने के लिए Confirm दबाएँ।"},
    "donors": {
        "en": "I found {count} registered donor(s){group}.",
        "bn": "আমি {count} জন নিবন্ধিত রক্তদাতা পেয়েছি{group}।",
        "hi": "मुझे {count} पंजीकृत रक्तदाता मिले{group}।"},
    "donor_form": {
        "en": "Please complete the blood donor registration form and press Confirm.",
        "bn": "রক্তদাতা নিবন্ধন ফর্মটি পূরণ করে Confirm চাপুন।",
        "hi": "कृपया रक्तदाता पंजीकरण फ़ॉर्म भरें और Confirm दबाएँ।"},
    "blood_request": {
        "en": "Select a donor and press Confirm to send a blood request notification. It is only sent after you confirm.",
        "bn": "একজন দাতা বেছে নিয়ে রক্তের অনুরোধ পাঠাতে Confirm চাপুন। আপনি নিশ্চিত করার পরেই পাঠানো হবে।",
        "hi": "दाता चुनें और रक्त अनुरोध भेजने के लिए Confirm दबाएँ। पुष्टि के बाद ही भेजा जाएगा।"},
    "city_info": {
        "en": "Here is information about your city.",
        "bn": "এখানে আপনার শহরের তথ্য রয়েছে।",
        "hi": "यह रही आपके शहर की जानकारी।"},
    "how_to_reach": {
        "en": "Here is how to reach the city by road, train and air.",
        "bn": "সড়ক, ট্রেন ও বিমানপথে কীভাবে পৌঁছাবেন তা এখানে দেওয়া হল।",
        "hi": "सड़क, ट्रेन और हवाई मार्ग से शहर कैसे पहुँचें, यह रहा।"},
    "city_idea_form": {
        "en": "Share your idea for the city. Choose a category, write your remark and press Confirm.",
        "bn": "শহরের জন্য আপনার আইডিয়া জানান। বিভাগ বেছে মন্তব্য লিখে Confirm চাপুন।",
        "hi": "शहर के लिए अपना विचार साझा करें। श्रेणी चुनें, टिप्पणी लिखें और Confirm दबाएँ।"},
    "activity": {
        "en": "Here is a summary of your recent municipal activity. {pending}",
        "bn": "এখানে আপনার সাম্প্রতিক পৌর কার্যকলাপের সারাংশ। {pending}",
        "hi": "यह रहा आपकी हाल की नगर गतिविधियों का सारांश। {pending}"},
    "pending_actions": {
        "en": "You have {n} item(s) that need attention.",
        "bn": "আপনার {n}টি বিষয়ে মনোযোগ প্রয়োজন।",
        "hi": "आपके {n} मामलों पर ध्यान देना ज़रूरी है।"},
    "rag_answer": {
        "en": "Here is what the official guides say:",
        "bn": "অফিসিয়াল নির্দেশিকা অনুযায়ী:",
        "hi": "आधिकारिक मार्गदर्शिका के अनुसार:"},
    "rag_none": {
        "en": "I couldn't find this in the approved municipal documents, so I won't guess. Please contact your ULB office, or ask me about complaints, collection, payments, toilets, blood donors or city information.",
        "bn": "অনুমোদিত পৌর নথিতে এটি পাওয়া যায়নি, তাই আমি অনুমান করব না। আপনার ULB অফিসে যোগাযোগ করুন, অথবা অভিযোগ, সংগ্রহ, পেমেন্ট, শৌচালয়, রক্তদাতা বা শহরের তথ্য সম্পর্কে জিজ্ঞাসা করুন।",
        "hi": "यह जानकारी स्वीकृत नगर दस्तावेज़ों में नहीं मिली, इसलिए मैं अनुमान नहीं लगाऊँगा। अपने ULB कार्यालय से संपर्क करें, या शिकायत, संग्रह, भुगतान, शौचालय, रक्तदाता या शहर की जानकारी के बारे में पूछें।"},
    "unavailable": {
        "en": "Sorry, I can't get this right now: {reason}",
        "bn": "দুঃখিত, এই মুহূর্তে এটি পাওয়া যাচ্ছে না: {reason}",
        "hi": "क्षमा करें, अभी यह उपलब्ध नहीं है: {reason}"},
    "api_error": {
        "en": "The department service did not respond successfully ({reason}). Please try again later. Nothing was submitted.",
        "bn": "বিভাগীয় পরিষেবা সফলভাবে সাড়া দেয়নি ({reason})। পরে আবার চেষ্টা করুন। কিছুই জমা হয়নি।",
        "hi": "विभागीय सेवा ने सफलतापूर्वक उत्तर नहीं दिया ({reason})। कृपया बाद में पुनः प्रयास करें। कुछ भी जमा नहीं हुआ।"},
    "submitted_grievance": {
        "en": "Your complaint has been registered. Complaint number: {no}. Current level: {level}. Expected resolution by: {due}.",
        "bn": "আপনার অভিযোগ নথিভুক্ত হয়েছে। অভিযোগ নম্বর: {no}। বর্তমান স্তর: {level}। প্রত্যাশিত সমাধান: {due}।",
        "hi": "आपकी शिकायत दर्ज हो गई है। शिकायत संख्या: {no}। वर्तमान स्तर: {level}। अपेक्षित समाधान: {due}।"},
    "submitted": {
        "en": "Done. {message}",
        "bn": "সম্পন্ন হয়েছে। {message}",
        "hi": "पूर्ण हुआ। {message}"},
    "cancelled": {
        "en": "Cancelled. Nothing was submitted.",
        "bn": "বাতিল করা হয়েছে। কিছুই জমা হয়নি।",
        "hi": "रद्द किया गया। कुछ भी जमा नहीं हुआ।"},
    "unknown": {
        "en": "I'm not sure I understood. I can check your garbage collection, complaints, payments, notifications and house details, register complaints, find toilets and blood donors, and share city information.",
        "bn": "আমি ঠিক বুঝতে পারিনি। আমি আপনার বর্জ্য সংগ্রহ, অভিযোগ, পেমেন্ট, বিজ্ঞপ্তি ও বাড়ির বিবরণ দেখতে, অভিযোগ জানাতে, শৌচালয় ও রক্তদাতা খুঁজতে এবং শহরের তথ্য দিতে পারি।",
        "hi": "मैं ठीक से समझ नहीं पाया। मैं आपका कचरा संग्रह, शिकायतें, भुगतान, सूचनाएँ और घर का विवरण देख सकता हूँ, शिकायत दर्ज कर सकता हूँ, शौचालय व रक्तदाता खोज सकता हूँ और शहर की जानकारी दे सकता हूँ।"},
}


def t(key: str, lang: str, **params) -> str:
    entry = T.get(key, {})
    text = entry.get(lang) or entry.get("en") or key
    try:
        return text.format(**params)
    except (KeyError, IndexError):
        return text
