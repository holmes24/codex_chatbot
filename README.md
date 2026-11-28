# Citizen Assistant

A standalone FastAPI chat service for the existing West Bengal Citizen App. The local web screen is a demo client. It starts a session for a fictional citizen, searches the supplied service guides and walks through confirmed actions without sending them to the department.

## Run the local assistant

From this directory on Windows, run `.\start.ps1` and open http://127.0.0.1:8766. For a fresh installation run `uv venv --python 3.12 .venv` followed by `uv pip install --python .venv/Scripts/python.exe -r requirements.txt`.

Try “Show my House ID”, “How do I give toilet feedback?”, “Raise a complaint”, “Find B+ donors”, “Submit a city idea” and “My activity summary”. General guidance uses local term retrieval weighted by document frequency and quotes a matching guide with its source. The local assistant uses English text. No cloud credentials are needed.

## Connect the Android app

The existing Citizen App backend authenticates the Android user using its existing login. It derives the citizen ID and wallet ID from that verified login. It calls the chatbot on behalf of the user. Serve the integration over HTTPS.

1. Configure the same high-entropy secret (at least 32 characters) as CITIZEN_GATEWAY_SECRET on the two backends. Keep this credential on the servers.
2. From the trusted backend, POST /api/sessions with Authorization: Bearer <gateway secret> and JSON {"citizen_id":5,"wallet_id":"<verified wallet>"}. Return the resulting short-lived chatbot token to this signed-in user. A session lasts 30 minutes.
3. The Android chat screen sends POST /api/chat with Authorization: Bearer <chatbot token> and JSON {"message":"Show my House ID"}. Render message, optional details, items and source. Use mode to identify demo output. Reuse the token across messages.
4. When a reply includes draft, render its fields using the returned types and select options. POST {"fields":{...}} to /api/drafts/{id}/review. Send JPEG photo bytes as base64 without a data URL prefix (2 MB limit). Show the returned details. After an explicit confirmation send {"review_token":"<returned token>"} to /api/drafts/{id}/confirm. To cancel, DELETE /api/drafts/{id}. A repeated successful confirmation returns the same receipt for the session.
5. DELETE /api/sessions/current on logout. Session expiry requires a fresh exchange through the authenticated host backend.

Interactive REST contract: http://127.0.0.1:8766/docs. The Android repository was not supplied, so the host app still needs its chat screen or client wiring.

## Department connectivity

CITIZEN_MODE defaults to demo. Use live only with the department-approved credentials and integration environment. Set CITIZEN_APP_ID to the authorised application ID (default 1). Configure DEPT_API_KEY and DEPT_API_KEY_HEADER if required. The department base URLs and endpoints are in [department.py](department.py). Live mode requires the trusted backend session exchange. The standalone browser demo is disabled in live mode.

Connected request formats cover citizen profile, grievance master data and multipart submission, donor directory/registration/request notification, toilet locator/feedback, city information/travel and idea submission. The app does not store citizen data in its guide index. Successful actions appear in the current session’s activity summary.

The garbage tracking sample has no vehicle rows or citizen assignment contract. The grievance status endpoint lacks a response body. Both intents return an explicit unavailable state. Payments, house collection records, notices, edit/reopen eligibility, personal donor status and blood request tracking also require confirmed department APIs. Proactive alerts require a backend event feed and notification integration.

Sessions, drafts and receipts are in memory. Run one worker for this starter. Restarts clear sessions. Production deployment requires persistent session and submission state plus a department reconciliation process for uncertain write outcomes. External department calls and Android sign-in have not been exercised here.
