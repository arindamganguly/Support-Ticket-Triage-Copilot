export type TicketTopic =
  | "billing"
  | "technical_issue"
  | "account_access"
  | "order_delivery"
  | "cancellation"
  | "other";

export type TicketUrgency = "low" | "medium" | "high" | "critical";

export type UserRole = "admin" | "agent";

export interface AuthUser {
  id: string;
  name: string;
  email: string;
  role: UserRole;
  is_active: boolean;
  is_verified: boolean;
}

export interface RegisterRequest {
  name: string;
  email: string;
  password: string;
}

export interface RegisterResponse {
  message: string;
  email: string;
  requires_verification: boolean;
  email_sent: boolean;
  user: AuthUser;
}

export interface VerifyEmailRequest {
  email: string;
  otp: string;
}

export interface VerifyEmailResponse {
  message: string;
  verified: boolean;
}

export interface ResendOTPRequest {
  email: string;
}

export interface ResendOTPResponse {
  message: string;
}

export interface LoginRequest {
  email: string;
  password: string;
}

export interface LoginResponse {
  message: string;
  user: AuthUser;
  csrf_token: string;
}

export interface LogoutResponse {
  message: string;
}

export interface AuthMeResponse {
  user: AuthUser;
  csrf_token: string;
}

export interface HealthResponse {
  status: string;
  app_name: string;
  version: string;
  llm_provider: string;
  llm_model: string;
  provider_configured: boolean;
  fallback_mode: boolean;
}

export interface TriageRequest {
  ticket_text: string;
}

export interface TriageResponse {
  ticket_id: string;
  created_at: string;
  topic: TicketTopic;
  urgency: TicketUrgency;
  priority_score: number;
  confidence: number;
  reason: string;
  suggested_next_step: string;
  draft_reply: string;
  human_review_required: boolean;
  provider: string;
  used_fallback: boolean;
  fallback_reason: string | null;
}

export interface TicketHistoryItem {
  ticket_id: string;
  ticket_preview: string;
  topic: TicketTopic;
  urgency: TicketUrgency;
  priority_score: number;
  confidence: number;
  human_review_required: boolean;
  provider: string;
  used_fallback: boolean;
  created_at: string;
}

export interface TicketHistoryListResponse {
  items: TicketHistoryItem[];
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
}

export interface TicketDetailResponse {
  ticket_id: string;
  ticket_text: string;
  topic: TicketTopic;
  urgency: TicketUrgency;
  priority_score: number;
  confidence: number;
  reason: string;
  suggested_next_step: string;
  draft_reply: string;
  human_review_required: boolean;
  provider: string;
  used_fallback: boolean;
  fallback_reason: string | null;
  created_at: string;
}

export interface SampleTicket {
  id: string;
  ticket_text: string;
  expected_topic: TicketTopic;
  expected_urgency: TicketUrgency;
  expected_human_review: boolean;
}

export interface SampleTicketsResponse {
  total: number;
  tickets: SampleTicket[];
  dataset_note: string;
}

export interface TicketEvaluationResult {
  id: string;
  ticket_text: string;
  expected_topic: TicketTopic;
  expected_urgency: TicketUrgency;
  predicted_topic: TicketTopic;
  predicted_urgency: TicketUrgency;
  priority_score: number;
  confidence: number;
  topic_correct: boolean;
  urgency_correct: boolean;
  exact_match: boolean;
  human_review_required: boolean;
  reason: string;
  used_fallback: boolean;
  provider: string;
  error: string | null;
}

export interface EvaluationSummaryResponse {
  total_tickets: number;
  topic_correct: number;
  topic_accuracy: number;
  urgency_correct: number;
  urgency_accuracy: number;
  exact_match_correct: number;
  exact_match_accuracy: number;
  fallback_count: number;
  fallback_rate: number;
  manual_minutes_per_ticket: number;
  assisted_minutes_per_ticket: number;
  estimated_minutes_saved: number;
  provider: string;
  used_fallback_any: boolean;
  dataset_note: string;
  results: TicketEvaluationResult[];
}

export const TOPIC_LABELS: Record<TicketTopic, string> = {
  billing: "Billing",
  technical_issue: "Technical Issue",
  account_access: "Account Access",
  order_delivery: "Order / Delivery",
  cancellation: "Cancellation",
  other: "Other",
};

export const URGENCY_LABELS: Record<TicketUrgency, string> = {
  low: "Low",
  medium: "Medium",
  high: "High",
  critical: "Critical",
};

export interface AdminOverviewResponse {
  total_users: number;
  admin_count: number;
  agent_count: number;
  active_users: number;
  disabled_users: number;
  total_tickets: number;
}

export interface AdminUserItem {
  id: string;
  name: string;
  email: string;
  role: UserRole;
  is_verified: boolean;
  is_active: boolean;
  created_at: string;
  updated_at: string;
}

export interface AdminUsersListResponse {
  items: AdminUserItem[];
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
}

export interface AdminUserActionResponse {
  message: string;
  user: AdminUserItem;
}

export interface AdminTicketItem {
  ticket_id: string;
  ticket_preview: string;
  topic: TicketTopic;
  urgency: TicketUrgency;
  priority_score: number;
  confidence: number;
  human_review_required: boolean;
  provider: string;
  used_fallback: boolean;
  created_at: string;
  owner_id: string | null;
  owner_name: string | null;
  owner_email: string | null;
}

export interface AdminTicketsListResponse {
  items: AdminTicketItem[];
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
}
