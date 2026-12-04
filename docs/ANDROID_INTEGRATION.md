# Adding the chatbot to the existing Citizen App (Android)

The chatbot backend calls the same department APIs the app already uses. The app only needs a chat
entry point (for example an "Ask Assistant" icon on the home screen) and must pass the logged-in citizen.

## Option A - WebView (fastest)
Host the `frontend` build (`npm run build` -> `frontend/dist`) behind the backend URL and open it in a WebView:

```kotlin
val url = "https://<chatbot-host>/?citizenId=${user.id}&walletId=${user.walletId}"
webView.settings.javaScriptEnabled = true
webView.settings.domStorageEnabled = true      // the chat keeps its session in sessionStorage
webView.loadUrl(url)
```
`?ask=<text>` can be added to open the chat with a question already asked.

## Option B - native Jetpack Compose screen calling the REST API

```kotlin
interface ChatbotApi {
    @POST("api/v1/auth/session") suspend fun start(@Body body: StartSession): SessionResponse
    @POST("api/v1/chat") suspend fun chat(@Header("Authorization") auth: String, @Body body: ChatRequest): ChatResponse
    @POST("api/v1/chat/confirm") suspend fun confirm(@Header("Authorization") auth: String, @Body body: ConfirmRequest): ChatResponse
    @Multipart @POST("api/v1/chat/upload")
    suspend fun upload(@Header("Authorization") auth: String, @Part file: MultipartBody.Part): UploadResponse
}

data class StartSession(val citizen_id: Int, val wallet_id: String)
data class SessionResponse(val token: String)
data class ChatRequest(val session_id: String, val message: String, val language: String = "auto")   // auto | en | bn | hi
data class ConfirmRequest(val session_id: String, val action_id: String, val decision: String, val fields: Map<String, Any?>)
data class ChatResponse(
    val message: String,          // text to show in the bubble
    val intent: String,
    val cards: List<Map<String, Any?>>,     // type = profile | toilets | donors | city_info | how_to_reach | records | action | receipt | unavailable
    val requires_confirmation: Boolean,     // true when a card of type "action" (a form to confirm) is included
    val sources: List<Map<String, Any?>>,
    val status: String
)
```

Flow:
1. After login, call `auth/session` with the citizen id and walletId the app already holds. Keep the `token`.
2. Send each message to `chat` with `Authorization: Bearer <token>`. Render `message`, then each card.
3. A card with `type = "action"` is a draft (complaint, toilet feedback, donor registration, blood request, city idea).
   Show its `fields` and `options` as a form. For a complaint, upload the photo first (`chat/upload` -> `upload_id`, set it as `photo_upload_id`).
   On Confirm, call `chat/confirm` with `decision = "confirm"` and the edited `fields`. The response contains a `receipt` card
   (for example the `complaintNo` returned by `/api/Grievance/submit`).

## Before go-live
* **API key** - set `DEPT_API_KEY`, `DEPT_API_KEY_HEADER` and `DEPARTMENT_API_MODE=live` in `backend/.env`.
* **Verify the citizen** - the documented APIs include no token-verification endpoint, so `auth/session` currently trusts the
  citizen id it receives. Before production, have it verify the app's login token (or call the chatbot from the app's own backend).
* **HTTPS** - serve the chatbot behind HTTPS.
