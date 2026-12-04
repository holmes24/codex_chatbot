# West Bengal Citizen App - Chatbot

A chatbot for the existing West Bengal Citizen App. It uses **only the 16 endpoints in
`West_Bengal_Citizen_API_Integration_Documentation.docx`**: it registers complaints (with a photo), checks complaint status,
finds toilets and blood donors, sends blood requests and toilet feedback, shares city information, and answers how-to
questions from the app's help guides, in English, Bengali or Hindi.

```
Citizen App (Android) / chat web page
        │  POST /api/v1/chat
        ▼
FastAPI chatbot ── intent + tools (OpenAI tool calling, or rule-based without a key)
        │                      │
   help guides (RAG)      department API clients ──► wbgrievanceapi / wbrewardapi  (or the local mock)
```

## Run

```powershell
.\start.ps1
```
* Chat: http://localhost:5173 (sign in with citizen ID **5**, the sample id from the API document)
* API docs: http://127.0.0.1:8000/docs, health: http://127.0.0.1:8000/health

Tests: `cd backend; .venv\Scripts\python -m pytest -q`

## Switch to the real department APIs
Set the service credentials in `backend/.env` and restart the backend.

```
DEPARTMENT_API_MODE=live
xApiKey=<Reward service key>
X-API-KEY=<Grievance service key>
```
Until then `DEPARTMENT_API_MODE=mock` serves the documented endpoints with the document's sample responses
(`backend/mock_department`), and the UI shows a **TEST DATA** badge.

Optional: `OPENAI_API_KEY=<key>` turns on the AI model (then run `python -m scripts.ingest` to rebuild the guide index with OpenAI embeddings).

## Safety
* Citizen identity comes from `GetCitizenById` at session start, never from chat text.
* Nothing is submitted without the citizen pressing **Confirm**. Each request runs once, and an identical complaint is blocked for 10 minutes. POSTs are never retried automatically.
* Donor contact details are never shown, and mobile numbers are masked.
* Questions about services without an API (payments, collection history, notifications, ...) are declined honestly.

More: `docs/ANDROID_INTEGRATION.md`, `docs/API_CAPABILITY_MATRIX.md`, `docs/IMPLEMENTATION_STATUS.md`.
