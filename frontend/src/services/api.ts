import type { ChatResponse, Lang } from "../types";

const KEY = "wbca.session";

interface StoredSession { token: string; citizenId: number; walletId: string; name: string; houseId: string }

let session: StoredSession | null = null;
try { session = JSON.parse(sessionStorage.getItem(KEY) || "null"); } catch { session = null; }

export class ApiError extends Error {
  constructor(message: string, public status: number) { super(message); }
}

function save(s: StoredSession | null) {
  session = s;
  try { s ? sessionStorage.setItem(KEY, JSON.stringify(s)) : sessionStorage.removeItem(KEY); } catch { /* storage unavailable */ }
}

/** Starts a chatbot session for the citizen logged in to the Citizen App (the Android app passes these values). */
async function signIn(citizenId: number, walletId: string): Promise<StoredSession> {
  const r = await fetch("/api/v1/auth/session", {
    method: "POST", headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ citizen_id: citizenId, wallet_id: walletId }),
  }).catch(() => { throw new ApiError("Cannot reach the chatbot service. Is the backend running on port 8000?", 0); });
  const body = await r.json().catch(() => ({}));
  if (!r.ok) throw new ApiError(typeof body.detail === "string" ? body.detail : "Sign-in failed", r.status);
  const s = { token: body.token, citizenId, walletId, name: body.citizen.name, houseId: body.citizen.house_id };
  save(s);
  return s;
}

async function request<T>(path: string, init: RequestInit = {}, retry = true): Promise<T> {
  if (!session) throw new ApiError("Not signed in", 401);
  const headers = new Headers(init.headers);
  headers.set("Authorization", `Bearer ${session.token}`);
  if (init.body && !(init.body instanceof FormData)) headers.set("Content-Type", "application/json");
  let r: Response;
  try {
    r = await fetch(path, { ...init, headers });
  } catch {
    throw new ApiError("Cannot reach the chatbot service. Please check your connection.", 0);
  }
  if (r.status === 401 && retry) {  // session expired -> re-open it for the same citizen
    await signIn(session.citizenId, session.walletId);
    return request<T>(path, init, false);
  }
  if (!r.ok) {
    const body = await r.json().catch(() => ({}));
    throw new ApiError(typeof body.detail === "string" ? body.detail : "Request failed", r.status);
  }
  return r.json();
}

export const api = {
  current: () => session,
  signIn,
  signOut: () => save(null),
  health: () => fetch("/health").then((r) => r.json()),
  chat: (session_id: string, message: string, language: Lang) =>
    request<ChatResponse>("/api/v1/chat", { method: "POST", body: JSON.stringify({ session_id, message, language }) }),
  confirm: (session_id: string, action_id: string, decision: "confirm" | "cancel", fields: Record<string, any>, language: string) =>
    request<ChatResponse>("/api/v1/chat/confirm", { method: "POST", body: JSON.stringify({ session_id, action_id, decision, fields, language }) }),
  startAction: (type: string, args: Record<string, any> = {}, session_id = "") =>
    request<ChatResponse>("/api/v1/chat/action", { method: "POST", body: JSON.stringify({ type, args, session_id }) }),
  upload: (file: File) => {
    const fd = new FormData();
    fd.append("file", file);
    return request<{ upload_id: string; size: number }>("/api/v1/chat/upload", { method: "POST", body: fd });
  },
  history: () => request<{ conversations: { session_id: string; title: string; updated_at: number; messages: number }[] }>("/api/v1/chat/history"),
  conversation: (id: string) => request<{ messages: any[] }>(`/api/v1/chat/history?session_id=${encodeURIComponent(id)}`),
};
