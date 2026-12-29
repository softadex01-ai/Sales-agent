export type User = {
  id: string;
  email: string;
  role: "super_admin" | "company_admin" | "team_member";
  company_id: string | null;
};

export type Analytics = {
  conversations_total: number;
  escalations: number;
  auto_resolved_percent: number;
  tickets_by_status: Record<string, number>;
  total_tokens: number;
};

export type ConversationSummary = {
  id: string;
  customer_id: string;
  channel: string;
  mode: string;
  status: string;
  escalated: boolean;
  sentiment: string;
  handoff_note: string;
  last_message_at: number;
};

export type ChatMessage = {
  id: number;
  role: string;
  content: string;
  packet_ids_json: string;
  ts: number;
};

export type TicketSummary = {
  id: number;
  ticket_number?: string;
  customer: string;
  channel: string;
  type?: string;
  summary: string;
  sentiment: string;
  warranty_status?: string;
  status: string;
  ts: number;
};

export type Product = {
  id: string;
  name: string;
  model: string;
  category: string;
  warranty_months: number;
};

export type Customer = {
  id: string;
  channel: string;
  external_id: string;
  name: string;
  phone: string;
  email: string;
  city: string;
};

export type TeamMember = {
  id: string;
  email: string;
  role: string;
  status: string;
};

export type Company = {
  id: string;
  slug: string;
  name: string;
  status: string;
  plan?: string;
  daily_token_budget?: number;
};
