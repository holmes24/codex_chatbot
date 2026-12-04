# Implementation status - 28 Nov 2026

| Item | Status |
|---|---|
| Chatbot backend (FastAPI) using only the 16 documented endpoints | Done, tested |
| Session start from `GetCitizenById` (citizen identity never trusted from chat messages) | Done |
| Complaint registration: draft from the message → form with categories from the API → photo → Review → Confirm → `complaintNo` | Done, tested against the mock |
| Complaint status by registered mobile | Done; fields shown as returned (format undocumented) |
| Toilets + feedback, blood donors + request + registration, city info, how to reach, My City My Idea | Done, tested against the mock |
| Garbage van tracking | Done; reports "no vehicle data" when `data` is empty (as in the captured log) |
| Help/how-to answers (RAG over 12 guides in English, Bengali, Hindi, with sources) | Done, tested |
| English / Bengali / Hindi (auto-detect + selector) | Done |
| Chat UI (web; usable in an Android WebView) | Done |
| OpenAI tool calling | Implemented, tested with a mocked client - **needs `OPENAI_API_KEY`**; without it a rule-based router is used |
| Real department servers | **Blocked: API key + header name needed** |
| Android app integration | Guide + Kotlin samples in `ANDROID_INTEGRATION.md`; app source not available here |

Tests: `cd backend; .venv\Scripts\python -m pytest -q` → 38 passed (mock department APIs, request formats for the real URLs, intents, RAG, confirm flow, duplicate protection, session isolation, mocked OpenAI loop).
