import { Loader2, LogIn } from "lucide-react";
import { useEffect, useState } from "react";
import { ChatProvider } from "./hooks/useChat";
import { ChatPage } from "./features/chat/ChatPage";
import { api } from "./services/api";

/**
 * In the Android app the logged-in citizen's id and walletId are passed in automatically
 * (see docs/ANDROID_INTEGRATION.md). This screen is only for testing the chatbot in a browser.
 */
function SignIn({ onDone }: { onDone: () => void }) {
  const params = new URLSearchParams(window.location.search);
  const [citizenId, setCitizenId] = useState(params.get("citizenId") ?? "5");
  const [walletId, setWalletId] = useState(params.get("walletId") ?? "");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  // Opened from the Android app (WebView) with ?citizenId=...: start the chat straight away.
  useEffect(() => {
    if (params.get("citizenId")) void start();
  }, []); // eslint-disable-line react-hooks/exhaustive-deps

  async function go(e: React.FormEvent) {
    e.preventDefault();
    await start();
  }

  async function start() {
    setBusy(true);
    setError("");
    try {
      await api.signIn(Number(citizenId), walletId.trim());
      onDone();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Sign-in failed");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="grid min-h-full place-items-center p-4">
      <form onSubmit={go} className="card w-full max-w-sm space-y-4 p-6">
        <div className="flex items-center gap-3">
          <img src="/favicon.svg" alt="" className="size-11 rounded-xl" />
          <div><p className="font-bold text-ink-900">Citizen Assistant</p><p className="text-xs text-ink-500">West Bengal Citizen App</p></div>
        </div>
        <div>
          <label className="label" htmlFor="cid">Citizen ID</label>
          <input id="cid" className="input" inputMode="numeric" value={citizenId} onChange={(e) => setCitizenId(e.target.value.replace(/\D/g, ""))} required />
          <p className="mt-1 text-xs text-ink-500">The id of the citizen logged in to the Citizen App (loaded via GetCitizenById).</p>
        </div>
        <div>
          <label className="label" htmlFor="wid">Wallet ID (optional)</label>
          <input id="wid" className="input" value={walletId} onChange={(e) => setWalletId(e.target.value)} />
          <p className="mt-1 text-xs text-ink-500">Needed for toilet feedback and blood donor registration.</p>
        </div>
        {error && <p className="rounded-lg bg-rose-50 px-3 py-2 text-sm text-rose-700 ring-1 ring-rose-200">{error}</p>}
        <button className="btn-primary w-full" disabled={busy || !citizenId}>{busy ? <Loader2 className="size-4 animate-spin" /> : <LogIn className="size-4" />} Start chat</button>
      </form>
    </div>
  );
}

export default function App() {
  const [signedIn, setSignedIn] = useState(() => !!api.current());
  if (!signedIn) return <SignIn onDone={() => setSignedIn(true)} />;
  return (
    <ChatProvider>
      <ChatPage onSignOut={() => { api.signOut(); setSignedIn(false); }} />
    </ChatProvider>
  );
}
