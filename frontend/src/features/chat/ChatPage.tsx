import {
  Bot, BookOpen, ChevronDown, ClipboardList, Droplet, History, Home, Landmark, Languages, LogOut, MapPin, MessageSquareWarning,
  Mic, MicOff, Plus, SendHorizontal, Truck, User, Wifi, WifiOff,
} from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { useChat } from "../../hooks/useChat";
import { api } from "../../services/api";
import type { ChatMessage, Lang } from "../../types";
import { CardRenderer } from "./cards/ResultCards";
import { TestDataTag } from "../../components/ui/primitives";

const WELCOME: Record<string, (name: string) => string> = {
  en: (n) => `Namaskar${n ? ", " + n : ""}! I'm your West Bengal Citizen Assistant.\n\nI can register a cleanliness complaint, check your complaint status, find public toilets and blood donors, track the garbage van and share city information.\n\nHow can I help you today?`,
  bn: (n) => `নমস্কার${n ? ", " + n : ""}! আমি আপনার পশ্চিমবঙ্গ নাগরিক সহায়ক।\n\nআমি পরিচ্ছন্নতা অভিযোগ জানাতে, অভিযোগের অবস্থা দেখতে, পাবলিক শৌচালয় ও রক্তদাতা খুঁজতে, ময়লার গাড়ি ট্র্যাক করতে এবং শহরের তথ্য দিতে পারি।\n\nআজ কীভাবে সাহায্য করতে পারি?`,
  hi: (n) => `नमस्कार${n ? ", " + n : ""}! मैं आपका पश्चिम बंगाल नागरिक सहायक हूँ।\n\nमैं स्वच्छता शिकायत दर्ज करने, शिकायत की स्थिति देखने, सार्वजनिक शौचालय व रक्तदाता खोजने, कचरा गाड़ी ट्रैक करने और शहर की जानकारी देने में मदद कर सकता हूँ।\n\nआज मैं आपकी कैसे मदद करूँ?`,
};

const SUGGESTIONS: Record<string, { icon: any; text: string }[]> = {
  en: [
    { icon: MessageSquareWarning, text: "Garbage hasn't been collected for three days" },
    { icon: ClipboardList, text: "What is the status of my complaints?" },
    { icon: Truck, text: "Where is my garbage van?" },
    { icon: MapPin, text: "Find a public toilet" },
    { icon: Droplet, text: "Find B+ blood donors" },
    { icon: Home, text: "Show my house details" },
    { icon: Landmark, text: "How to reach the city by train?" },
    { icon: BookOpen, text: "How do I give toilet feedback?" },
  ],
  bn: [
    { icon: MessageSquareWarning, text: "তিন দিন ধরে ময়লা নেয়নি, অভিযোগ জানাতে চাই" },
    { icon: ClipboardList, text: "আমার অভিযোগের অবস্থা দেখাও" },
    { icon: Truck, text: "আমার ময়লার গাড়ি কোথায়?" },
    { icon: MapPin, text: "কাছাকাছি শৌচালয় খুঁজে দাও" },
    { icon: Droplet, text: "B+ রক্তদাতা খুঁজে দাও" },
    { icon: BookOpen, text: "অভিযোগ কীভাবে জানাবেন?" },
  ],
  hi: [
    { icon: MessageSquareWarning, text: "तीन दिन से कचरा नहीं उठा, शिकायत दर्ज करनी है" },
    { icon: ClipboardList, text: "मेरी शिकायतें दिखाओ" },
    { icon: Truck, text: "मेरी कचरा गाड़ी कहाँ है?" },
    { icon: MapPin, text: "पास में सार्वजनिक शौचालय खोजें" },
    { icon: Droplet, text: "B+ रक्तदाता खोजें" },
    { icon: BookOpen, text: "शिकायत कैसे दर्ज करें?" },
  ],
};

const LANGS: { v: Lang; label: string }[] = [
  { v: "auto", label: "Auto" }, { v: "en", label: "English" }, { v: "bn", label: "বাংলা" }, { v: "hi", label: "हिन्दी" },
];
const SPEECH_LANG: Record<string, string> = { en: "en-IN", bn: "bn-IN", hi: "hi-IN", auto: "en-IN" };

function Message({ m }: { m: ChatMessage }) {
  const chat = useChat();
  if (m.role === "user") {
    return (
      <div className="flex justify-end animate-rise">
        <div className="flex max-w-[85%] items-end gap-2">
          <div className="rounded-2xl rounded-br-md brand-gradient px-4 py-2.5 text-sm text-white shadow-sm whitespace-pre-wrap break-words">{m.content}</div>
          <div className="grid size-8 shrink-0 place-items-center rounded-full bg-slate-200 text-ink-700"><User className="size-4" /></div>
        </div>
      </div>
    );
  }
  return (
    <div className="flex gap-2.5 animate-rise">
      <div className="grid size-8 shrink-0 place-items-center rounded-full brand-gradient text-white shadow-sm"><Bot className="size-4" /></div>
      <div className="min-w-0 max-w-[92%] flex-1 space-y-2.5 sm:max-w-[85%]">
        <div className={`inline-block max-w-full break-words rounded-2xl rounded-tl-md px-4 py-2.5 text-sm shadow-sm ring-1 whitespace-pre-wrap ${m.error ? "bg-rose-50 text-rose-800 ring-rose-200" : "bg-white text-ink-900 ring-slate-200"}`}>
          {m.content}
        </div>
        {m.cards?.map((c, i) => (
          <CardRenderer key={i} card={c} cb={{ onStartAction: chat.startAction, onActionDone: chat.appendResponse, conversationId: chat.conversationId,
            language: chat.language === "auto" ? "en" : chat.language }} />
        ))}
        {!!m.sources?.length && (
          <div className="flex flex-wrap items-center gap-1.5">
            <span className="inline-flex items-center gap-1 text-xs font-semibold text-ink-500"><BookOpen className="size-3.5" /> Source:</span>
            {m.sources.slice(0, 2).map((s, i) => <span key={i} title={s.source} className="chip bg-white text-ink-700 ring-1 ring-slate-200">{s.title}</span>)}
          </div>
        )}
      </div>
    </div>
  );
}

export function ChatPage({ onSignOut }: { onSignOut: () => void }) {
  const chat = useChat();
  const me = api.current();
  const [text, setText] = useState("");
  const [showHistory, setShowHistory] = useState(false);
  const [listening, setListening] = useState(false);
  const endRef = useRef<HTMLDivElement>(null);
  const recRef = useRef<any>(null);
  const health = useQuery({ queryKey: ["health"], queryFn: api.health, refetchInterval: 30000, retry: false });
  const history = useQuery({ queryKey: ["history", chat.messages.length], queryFn: api.history, enabled: showHistory });
  const online = health.isSuccess;
  const lang = chat.language === "auto" ? "en" : chat.language;
  const SpeechRec = (window as any).SpeechRecognition || (window as any).webkitSpeechRecognition;

  useEffect(() => { endRef.current?.scrollIntoView({ behavior: "smooth", block: "end" }); }, [chat.messages.length, chat.pending]);

  // Deep link from the Android app: /?ask=...
  const asked = useRef(false);
  useEffect(() => {
    const ask = new URLSearchParams(window.location.search).get("ask");
    if (ask && !asked.current) {
      asked.current = true;
      window.history.replaceState({}, "", "/");
      chat.send(ask.slice(0, 2000));
    }
  }, []); // eslint-disable-line react-hooks/exhaustive-deps

  const submit = () => { if (text.trim()) { chat.send(text); setText(""); } };

  function toggleVoice() {
    if (!SpeechRec) return;
    if (listening) { recRef.current?.stop(); return; }
    const rec = new SpeechRec();
    rec.lang = SPEECH_LANG[chat.language];
    rec.onresult = (e: any) => setText((t) => (t ? t + " " : "") + e.results[0][0].transcript);
    rec.onend = () => setListening(false);
    rec.onerror = () => setListening(false);
    recRef.current = rec;
    setListening(true);
    rec.start();
  }

  return (
    <div className="flex h-full flex-col">
      <header className="brand-gradient px-4 py-3 text-white shadow-sm sm:px-6">
        <div className="mx-auto flex max-w-3xl items-center gap-3">
          <img src="/favicon.svg" alt="" className="hidden size-10 rounded-xl ring-2 ring-white/30 sm:block" />
          <div className="min-w-0 flex-1">
            <h1 className="flex items-center gap-2 truncate text-base font-bold">Citizen Assistant {health.data?.department_api === "mock" && <TestDataTag className="!bg-white/15 !text-white !ring-white/30" />}</h1>
            <p className="flex items-center gap-1.5 truncate text-xs text-white/85">
              {online ? <Wifi className="size-3.5" /> : <WifiOff className="size-3.5" />}{online ? "Online" : "Offline"}
              {me && <span className="truncate">· {me.name} · House {me.houseId}</span>}
            </p>
          </div>
          <label className="relative">
            <span className="sr-only">Language</span>
            <Languages className="pointer-events-none absolute left-2 top-1/2 size-4 -translate-y-1/2 text-white/80" />
            <select value={chat.language} onChange={(e) => chat.setLanguage(e.target.value as Lang)}
              className="appearance-none rounded-xl bg-white/15 py-2 pl-7 pr-6 text-sm font-medium text-white outline-none ring-1 ring-white/30 focus:ring-white">
              {LANGS.map((l) => <option key={l.v} value={l.v} className="text-ink-900">{l.label}</option>)}
            </select>
            <ChevronDown className="pointer-events-none absolute right-1.5 top-1/2 size-4 -translate-y-1/2 text-white/80" />
          </label>
          <button className="hidden rounded-xl p-2 ring-1 ring-white/30 hover:bg-white/15 sm:block" onClick={() => setShowHistory((s) => !s)} aria-label="Conversation history"><History className="size-4" /></button>
          <button className="rounded-xl p-2 ring-1 ring-white/30 hover:bg-white/15" onClick={chat.newConversation} aria-label="New conversation"><Plus className="size-4" /></button>
          <button className="rounded-xl p-2 ring-1 ring-white/30 hover:bg-white/15" onClick={onSignOut} aria-label="Sign out"><LogOut className="size-4" /></button>
        </div>
      </header>
      {showHistory && (
        <div className="border-b border-slate-200 bg-white px-4 py-2 sm:px-6">
          <div className="mx-auto max-w-3xl">
            {history.data?.conversations?.length ? history.data.conversations.map((c) => (
              <button key={c.session_id} onClick={() => { chat.loadConversation(c.session_id); setShowHistory(false); }}
                className={`flex w-full items-center justify-between rounded-lg px-3 py-2 text-left text-sm hover:bg-slate-50 ${c.session_id === chat.conversationId ? "bg-brand-50" : ""}`}>
                <span className="truncate font-medium">{c.title}</span>
                <span className="shrink-0 text-xs text-ink-500">{new Date(c.updated_at * 1000).toLocaleTimeString("en-IN", { hour: "2-digit", minute: "2-digit" })}</span>
              </button>
            )) : <p className="px-3 py-2 text-sm text-ink-500">No previous conversations yet.</p>}
          </div>
        </div>
      )}

      <div className="min-h-0 flex-1 overflow-y-auto scroll-thin">
        <div className="mx-auto max-w-3xl space-y-5 px-4 py-6 sm:px-6">
          <div className="flex gap-2.5">
            <div className="grid size-8 shrink-0 place-items-center rounded-full brand-gradient text-white shadow-sm"><Bot className="size-4" /></div>
            <div className="max-w-[85%] rounded-2xl rounded-tl-md bg-white px-4 py-3 text-sm leading-relaxed text-ink-900 shadow-sm ring-1 ring-slate-200 whitespace-pre-wrap">{WELCOME[lang](me?.name?.split(" ")[0] ?? "")}</div>
          </div>
          {chat.messages.length === 0 && (
            <div className="grid gap-2 pl-10 sm:grid-cols-2">
              {SUGGESTIONS[lang].map(({ icon: Icon, text: s }) => (
                <button key={s} onClick={() => chat.send(s)}
                  className="group flex items-center gap-3 rounded-xl border border-slate-200 bg-white px-3.5 py-3 text-left text-sm font-medium text-ink-700 shadow-sm transition hover:-translate-y-0.5 hover:border-brand-300 hover:shadow-md">
                  <span className="grid size-8 shrink-0 place-items-center rounded-lg bg-brand-50 text-brand-600 group-hover:bg-brand-100"><Icon className="size-4" /></span>
                  {s}
                </button>
              ))}
            </div>
          )}
          {chat.messages.map((m) => <Message key={m.id} m={m} />)}
          {chat.pending && (
            <div className="flex gap-2.5">
              <div className="grid size-8 place-items-center rounded-full brand-gradient text-white"><Bot className="size-4" /></div>
              <div className="flex items-center gap-1 rounded-2xl bg-white px-4 py-3 ring-1 ring-slate-200" aria-label="Assistant is typing">
                <span className="typing-dot size-2 rounded-full bg-brand-400" /><span className="typing-dot size-2 rounded-full bg-brand-400" /><span className="typing-dot size-2 rounded-full bg-brand-400" />
              </div>
            </div>
          )}
          <div ref={endRef} />
        </div>
      </div>

      <div className="border-t border-slate-200/80 bg-white/90 px-4 py-3 backdrop-blur sm:px-6">
        <form className="mx-auto flex max-w-3xl items-end gap-2" onSubmit={(e) => { e.preventDefault(); submit(); }}>
          <div className="flex flex-1 items-end rounded-2xl border border-slate-200 bg-white px-3 py-1.5 shadow-sm focus-within:border-brand-400 focus-within:ring-4 focus-within:ring-brand-100">
            <textarea rows={1} value={text} maxLength={2000} onChange={(e) => setText(e.target.value)}
              onKeyDown={(e) => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); submit(); } }}
              placeholder={lang === "bn" ? "আপনার প্রশ্ন লিখুন..." : lang === "hi" ? "अपना प्रश्न लिखें..." : "Type your question..."}
              className="max-h-40 min-h-[40px] flex-1 resize-none bg-transparent py-2 text-sm outline-none placeholder:text-ink-300" aria-label="Message" />
            {SpeechRec && (
              <button type="button" onClick={toggleVoice} className={`mb-1 rounded-lg p-2 transition ${listening ? "bg-rose-50 text-rose-600" : "text-ink-500 hover:bg-slate-100"}`}
                aria-label={listening ? "Stop voice input" : "Voice input"}>
                {listening ? <MicOff className="size-4" /> : <Mic className="size-4" />}
              </button>
            )}
          </div>
          <button type="submit" className="btn-primary !size-12 !rounded-2xl !p-0" disabled={!text.trim() || chat.pending} aria-label="Send"><SendHorizontal className="size-5" /></button>
        </form>
        <p className="mx-auto mt-1.5 max-w-3xl text-center text-[11px] text-ink-300">Complaints and requests are submitted only after you press Confirm.</p>
      </div>
    </div>
  );
}
