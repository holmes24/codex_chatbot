export type Lang = "auto" | "en" | "bn" | "hi";

export interface Card {
  type: string;
  data: any;
  source: "mock" | "live";
}

export interface PendingAction {
  action_id: string;
  type: "grievance_submit" | "toilet_feedback" | "blood_donor_registration" | "blood_request" | "city_idea";
  status: string;
  title: string;
  fields: Record<string, any>;
  options: Record<string, any>;
  source: "mock" | "live";
}

export interface Source {
  title: string;
  section: string;
  source: string;
  document_id: string;
  page_number: number;
  score: number;
}

export interface ChatResponse {
  session_id: string;
  message: string;
  intent: string;
  language?: string;
  cards: Card[];
  actions: PendingAction[];
  requires_confirmation: boolean;
  sources: Source[];
  status: string;
  engine?: string;
  source?: "mock" | "live";
  errors?: Record<string, string>;
  result?: any;
}

export interface ChatMessage {
  id: string;
  role: "user" | "assistant";
  content: string;
  intent?: string;
  cards?: Card[];
  sources?: Source[];
  engine?: string;
  status?: string;
  error?: boolean;
}

