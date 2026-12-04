import { createContext, useCallback, useContext, useMemo, useState, type ReactNode } from "react";
import { api } from "../services/api";
import type { ChatMessage, ChatResponse, Lang } from "../types";

const newId = () => Math.random().toString(36).slice(2, 10) + Date.now().toString(36);

function readLang(): Lang {
  try { return (localStorage.getItem("wbca.lang") as Lang) || "auto"; } catch { return "auto"; }
}

interface ChatCtx {
  conversationId: string;
  messages: ChatMessage[];
  language: Lang;
  pending: boolean;
  setLanguage: (l: Lang) => void;
  send: (text: string) => Promise<void>;
  startAction: (type: string, args?: Record<string, any>) => Promise<void>;
  appendResponse: (r: ChatResponse) => void;
  newConversation: () => void;
  loadConversation: (id: string) => Promise<void>;
}

const Ctx = createContext<ChatCtx | null>(null);

export function ChatProvider({ children }: { children: ReactNode }) {
  const [conversationId, setConversationId] = useState(newId);
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [language, setLang] = useState<Lang>(readLang);
  const [pending, setPending] = useState(false);

  const setLanguage = (l: Lang) => {
    setLang(l);
    try { localStorage.setItem("wbca.lang", l); } catch { /* ignore */ }
  };

  const appendResponse = useCallback((r: ChatResponse) => {
    setMessages((m) => [...m, { id: newId(), role: "assistant", content: r.message, intent: r.intent, cards: r.cards,
      sources: r.sources, engine: r.engine, status: r.status }]);
  }, []);

  const send = useCallback(async (text: string) => {
    const msg = text.trim();
    if (!msg || pending) return;
    setMessages((m) => [...m, { id: newId(), role: "user", content: msg }]);
    setPending(true);
    try {
      appendResponse(await api.chat(conversationId, msg, language));
    } catch (e) {
      setMessages((m) => [...m, { id: newId(), role: "assistant", content: e instanceof Error ? e.message : "Something went wrong.", error: true }]);
    } finally {
      setPending(false);
    }
  }, [conversationId, language, pending, appendResponse]);

  const startAction = useCallback(async (type: string, args: Record<string, any> = {}) => {
    setPending(true);
    try {
      const r = await api.startAction(type, args, conversationId);
      appendResponse({ ...r, sources: [], requires_confirmation: true });
    } catch (e) {
      setMessages((m) => [...m, { id: newId(), role: "assistant", content: e instanceof Error ? e.message : "Something went wrong.", error: true }]);
    } finally {
      setPending(false);
    }
  }, [conversationId, appendResponse]);

  const newConversation = () => { setConversationId(newId()); setMessages([]); };

  const loadConversation = async (id: string) => {
    const r = await api.conversation(id);
    setConversationId(id);
    setMessages(r.messages.map((m: any) => ({ id: newId(), role: m.role, content: m.content, intent: m.intent,
      cards: (m.cards || []).filter((c: any) => c.type !== "action"), sources: m.sources })));
  };

  const value = useMemo(() => ({ conversationId, messages, language, pending, setLanguage, send, startAction, appendResponse, newConversation, loadConversation }),
    [conversationId, messages, language, pending, send, startAction, appendResponse]); // eslint-disable-line
  return <Ctx.Provider value={value}>{children}</Ctx.Provider>;
}

export function useChat() {
  const c = useContext(Ctx);
  if (!c) throw new Error("useChat outside provider");
  return c;
}
