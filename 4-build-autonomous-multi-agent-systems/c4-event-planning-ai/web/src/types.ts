// Mirrors the Pydantic models in src/event_planner/models.py and api.py.

export interface BriefInput {
  event_type: string;
  objective: string;
  attendees: number;
  budget_inr: number;
  duration_hours: number;
  date?: string | null;
  city?: string | null;
  venue_preference?: string | null;
}

export type PlanStatus = "ready" | "ready_with_warnings" | "needs_revision";

export interface AgentReport {
  role: string;
  summary: string;
  recommendations: string[];
  timeline: string[];
  estimated_cost_inr: number;
  risks: string[];
}

export interface Blueprint {
  status: PlanStatus;
  brief: BriefInput;
  strategy: string;
  budget_allocation: Record<string, number>;
  total_cost_inr: number;
  budget_remaining_inr: number;
  schedule: string[];
  preparation_timeline: string[];
  risks: string[];
  conflicts: string[];
  iterations: number;
  sections: Record<string, AgentReport>;
}

export interface PlanPayload {
  plan_id: string;
  blueprint: Blueprint;
}

export interface PlanSummary {
  id: string;
  status: PlanStatus;
  event_type: string;
  attendees: number;
  budget_inr: number;
  total_cost_inr: number;
}

export interface Me {
  id: number;
  email: string;
  credits: number;
}

export interface Token {
  access_token: string;
  token_type: string;
}

export interface PackInfo {
  key: string;
  name: string;
  credits: number;
  price_inr: number;
}

export interface ChatMessage {
  role: "assistant" | "user";
  content: string;
}

/** Quick-reply choices for the current question. "multi" choices are toggled, then sent together. */
export interface ChatOptions {
  mode: "single" | "multi" | "stepper" | "slider";
  kind?: "chips" | "cards";
  choices: { label: string; value: string }[];
  min?: number;
  max?: number;
  step?: number;
}

export interface ConversationSummary {
  id: string;
  title: string;
  status: "collecting" | "ready" | "planned";
  plan_id: string | null;
  updated_at: string | null;
  progress: number;
}

export interface ConversationView {
  id: string;
  status: "collecting" | "ready" | "planned";
  plan_id: string | null;
  messages: ChatMessage[];
  collected: { key: string; label: string; value: string }[];
  missing: string[];
  ready: boolean;
  options: ChatOptions | null;
}
