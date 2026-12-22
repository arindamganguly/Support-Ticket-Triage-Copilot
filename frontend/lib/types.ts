export type TicketTopic =
  | "billing"
  | "technical_issue"
  | "account_access"
  | "order_delivery"
  | "cancellation"
  | "other";

export type TicketUrgency = "low" | "medium" | "high" | "critical";

export type TicketStatus =
  | "open"
  | "in_progress"
  | "waiting_for_customer"
  | "resolved"
  | "closed";

export type AssignmentFilter = "all" | "assigned" | "unassigned";

export type UserRole = "admin" | "agent";

export interface AssignedAgentSummary {
  id: string;
  name: string;
  email: string;
}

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
  use_knowledge_base?: boolean;
  reply_language?: string;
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
  knowledge_assist?: KnowledgeAssistResponse | null;
  detected_language_code?: string | null;
  detected_language_name?: string | null;
  language_detected_at?: string | null;
  language_uncertain?: boolean;
}

export type SLAState = "on_track" | "at_risk" | "met" | "breached";
export type SLATargetType = "FIRST_RESPONSE" | "RESOLUTION";

export interface TicketHistoryItem {
  ticket_id: string;
  ticket_preview: string;
  topic: TicketTopic;
  urgency: TicketUrgency;
  status?: TicketStatus;
  priority_score: number;
  confidence: number;
  human_review_required: boolean;
  provider: string;
  used_fallback: boolean;
  created_at: string;
  assigned_agent?: AssignedAgentSummary | null;
  assigned_at?: string | null;
  first_response_due_at?: string | null;
  resolution_due_at?: string | null;
  first_responded_at?: string | null;
  first_response_sla_state?: SLAState | null;
  resolution_sla_state?: SLAState | null;
  detected_language_code?: string | null;
  detected_language_name?: string | null;
}

export interface TicketHistoryListResponse {
  items: TicketHistoryItem[];
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
}

export interface StatusHistoryActorSummary {
  id: string;
  name: string;
  email: string;
  role: string;
}

export interface TicketStatusHistoryItem {
  id: string;
  ticket_id: string;
  old_status: TicketStatus | null;
  new_status: TicketStatus;
  changed_by: StatusHistoryActorSummary;
  note: string | null;
  created_at: string;
}

export interface TicketStatusHistoryResponse {
  ticket_id: string;
  current_status: TicketStatus;
  allowed_next_statuses: TicketStatus[];
  can_update_status: boolean;
  items: TicketStatusHistoryItem[];
}

export interface UpdateTicketStatusResponse {
  message: string;
  ticket_id: string;
  status: TicketStatus;
  updated_at: string;
  allowed_next_statuses: TicketStatus[];
  history_entry: TicketStatusHistoryItem;
}

export interface TicketStatusCountsResponse {
  open: number;
  in_progress: number;
  waiting_for_customer: number;
  resolved: number;
  closed: number;
  total: number;
  scope: string;
}

export interface TicketDetailResponse extends TriageResponse {
  ticket_text: string;
  status?: TicketStatus;
  updated_at?: string;
  assigned_agent?: AssignedAgentSummary | null;
  assigned_at?: string | null;
  can_update_status?: boolean;
  allowed_next_statuses?: TicketStatus[];
  first_response_due_at?: string | null;
  resolution_due_at?: string | null;
  first_responded_at?: string | null;
  resolved_at?: string | null;
  first_response_sla_state?: SLAState | null;
  resolution_sla_state?: SLAState | null;
  can_record_first_response?: boolean;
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

export const STATUS_LABELS: Record<TicketStatus, string> = {
  open: "Open",
  in_progress: "In Progress",
  waiting_for_customer: "Waiting for Customer",
  resolved: "Resolved",
  closed: "Closed",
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
  status: TicketStatus;
  priority_score: number;
  confidence: number;
  human_review_required: boolean;
  provider: string;
  used_fallback: boolean;
  created_at: string;
  owner_id: string | null;
  owner_name: string | null;
  owner_email: string | null;
  assigned_to_id: string | null;
  assigned_agent: AssignedAgentSummary | null;
  assigned_at: string | null;
  first_response_due_at?: string | null;
  resolution_due_at?: string | null;
  first_responded_at?: string | null;
  first_response_sla_state?: SLAState | null;
  resolution_sla_state?: SLAState | null;
  detected_language_code?: string | null;
  detected_language_name?: string | null;
}

export interface AdminTicketsListResponse {
  items: AdminTicketItem[];
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
}

export interface AssignTicketResponse {
  message: string;
  changed: boolean;
  assignment_history_id: string | null;
  ticket: AdminTicketItem;
}

export interface TicketAssignmentHistoryItem {
  id: string;
  ticket_id: string;
  from_agent: AssignedAgentSummary | null;
  to_agent: AssignedAgentSummary;
  changed_by: AssignedAgentSummary;
  changed_at: string;
}

export interface TicketAssignmentHistoryResponse {
  items: TicketAssignmentHistoryItem[];
}

export interface AgentWorkloadItem {
  agent_id: string;
  name: string;
  email: string;
  active_ticket_count: number;
  open_count: number;
  in_progress_count: number;
  waiting_for_customer_count: number;
  total_assigned_count: number;
}

export interface AgentWorkloadListResponse {
  items: AgentWorkloadItem[];
}

export interface AgentTicketItem {
  ticket_id: string;
  ticket_preview: string;
  topic: TicketTopic;
  urgency: TicketUrgency;
  status: TicketStatus;
  priority_score: number;
  confidence: number;
  human_review_required: boolean;
  provider: string;
  used_fallback: boolean;
  created_at: string;
  assigned_at: string | null;
  first_response_due_at?: string | null;
  resolution_due_at?: string | null;
  first_responded_at?: string | null;
  first_response_sla_state?: SLAState | null;
  resolution_sla_state?: SLAState | null;
  detected_language_code?: string | null;
  detected_language_name?: string | null;
}

export interface AgentTicketsListResponse {
  items: AgentTicketItem[];
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
}

export interface SLAPolicyItem {
  id: string;
  urgency: TicketUrgency;
  first_response_minutes: number;
  resolution_minutes: number;
  warning_threshold_percent: number;
  is_active: boolean;
  created_at: string;
  updated_at: string;
}

export interface SLAPoliciesListResponse {
  items: SLAPolicyItem[];
}

export interface UpdateSLAPolicyRequest {
  first_response_minutes: number;
  resolution_minutes: number;
  warning_threshold_percent: number;
  is_active: boolean;
}

export interface SLATargetStatus {
  target_type: SLATargetType;
  due_at: string | null;
  completed_at: string | null;
  state: SLAState;
  minutes_remaining: number | null;
  warning_threshold_percent: number;
  is_active: boolean;
}

export interface TicketSLAEventItem {
  id: string;
  ticket_id: string;
  event_type: string;
  target_type: SLATargetType;
  old_state: string | null;
  new_state: string;
  occurred_at: string;
  details: string | null;
}

export interface TicketSLAOverviewResponse {
  ticket_id: string;
  urgency: TicketUrgency;
  ticket_status: TicketStatus;
  can_record_first_response: boolean;
  first_response: SLATargetStatus;
  resolution: SLATargetStatus;
  events: TicketSLAEventItem[];
}

export interface RecordFirstResponseResult {
  message: string;
  recorded: boolean;
  ticket_id: string;
  first_responded_at: string;
  first_response_sla_state: SLAState;
  event: TicketSLAEventItem | null;
}

export interface AdminSLASummaryResponse {
  at_risk_tickets: number;
  first_response_breaches: number;
  resolution_breaches: number;
  meeting_both_slas: number;
  active_evaluated_tickets: number;
}

export interface EscalationCheckResult {
  evaluated_tickets: number;
  events_created: number;
  notifications_created: number;
  failed_tickets: number;
}

export interface NotificationItem {
  id: string;
  recipient_user_id: string;
  ticket_id: string;
  event_type: string;
  title: string;
  message: string;
  is_read: boolean;
  created_at: string;
  read_at: string | null;
}

export interface NotificationListResponse {
  items: NotificationItem[];
  unread_count: number;
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
}

export interface NotificationActionResponse {
  message: string;
  notification: NotificationItem;
}

export interface MarkAllReadResponse {
  message: string;
  updated_count: number;
}

export type AnalyticsGroupBy = "day" | "week" | "month";
export type AnalyticsDatePreset = "7d" | "30d" | "90d" | "custom";

export interface AnalyticsFilterState {
  preset: AnalyticsDatePreset;
  startDate: string;
  endDate: string;
  category: "all" | TicketTopic;
  urgency: "all" | TicketUrgency;
  status: "all" | TicketStatus;
  agentId: string;
  groupBy: "auto" | AnalyticsGroupBy;
}

export interface AnalyticsPeriod {
  start: string;
  end: string;
  start_date: string;
  end_date: string;
  timezone: string;
  group_by: AnalyticsGroupBy;
}

export interface AnalyticsAppliedFilters {
  category: TicketTopic | null;
  urgency: TicketUrgency | null;
  status: TicketStatus | null;
  agent_id: string | null;
}

export interface AdminAnalyticsOverviewResponse {
  period: AnalyticsPeriod;
  filters: AnalyticsAppliedFilters;
  tickets_created: number;
  tickets_resolved: number;
  currently_open: number;
  average_first_response_seconds: number | null;
  first_response_eligible_count: number;
  average_resolution_seconds: number | null;
  resolution_eligible_count: number;
  sla_compliance_rate: number | null;
  sla_eligible_count: number;
  sla_met_count: number;
  sla_breached_count: number;
  sla_not_measurable_count: number;
  metric_notes: string[];
}

export interface AgentAnalyticsOverviewResponse {
  period: AnalyticsPeriod;
  filters: AnalyticsAppliedFilters;
  tickets_assigned_in_period: number;
  tickets_created: number;
  currently_assigned_active: number;
  currently_assigned_total: number;
  tickets_resolved: number;
  average_first_response_seconds: number | null;
  first_response_eligible_count: number;
  first_response_unattributed_count: number;
  average_resolution_seconds: number | null;
  resolution_eligible_count: number;
  sla_compliance_rate: number | null;
  sla_eligible_count: number;
  sla_met_count: number;
  sla_breached_count: number;
  sla_not_measurable_count: number;
  metric_notes: string[];
}

export interface TrendBucketItem {
  bucket: string;
  label: string;
  created_count: number;
  resolved_count: number;
  breached_count: number;
}

export interface TicketTrendsResponse {
  period: AnalyticsPeriod;
  filters: AnalyticsAppliedFilters;
  total_created: number;
  total_resolved: number;
  total_breached: number;
  series: TrendBucketItem[];
}

export interface CategoryDistributionItem {
  category: string;
  label: string;
  count: number;
  percentage: number;
}

export interface CategoryDistributionResponse {
  period: AnalyticsPeriod;
  filters: AnalyticsAppliedFilters;
  total_tickets: number;
  items: CategoryDistributionItem[];
}

export interface UrgencyDistributionItem {
  urgency: string;
  label: string;
  count: number;
  percentage: number;
}

export interface UrgencyDistributionResponse {
  period: AnalyticsPeriod;
  filters: AnalyticsAppliedFilters;
  total_tickets: number;
  items: UrgencyDistributionItem[];
}

export interface StatusDistributionItem {
  status: string;
  label: string;
  count: number;
  percentage: number;
}

export interface StatusDistributionResponse {
  period: AnalyticsPeriod;
  filters: AnalyticsAppliedFilters;
  total_tickets: number;
  basis: string;
  items: StatusDistributionItem[];
}

export interface AgentPerformanceItem {
  agent_id: string;
  name: string;
  email: string;
  is_active: boolean;
  active_workload: number;
  tickets_assigned_in_period: number;
  tickets_resolved_in_period: number;
  average_first_response_seconds: number | null;
  first_response_eligible_count: number;
  average_resolution_seconds: number | null;
  resolution_eligible_count: number;
  sla_compliance_rate: number | null;
  sla_eligible_count: number;
  sla_met_count: number;
  sla_breached_count: number;
}

export interface AgentPerformanceResponse {
  period: AnalyticsPeriod;
  filters: AnalyticsAppliedFilters;
  items: AgentPerformanceItem[];
}

export interface SLATargetBreakdown {
  met: number;
  breached: number;
  on_track: number;
  at_risk: number;
  missing: number;
}

export interface SLAUrgencyBreakdownItem {
  urgency: string;
  label: string;
  total: number;
  eligible: number;
  met: number;
  breached: number;
  not_measurable: number;
  compliance_rate: number | null;
}

export interface SLAPerformanceResponse {
  period: AnalyticsPeriod;
  filters: AnalyticsAppliedFilters;
  total_tickets: number;
  eligible_count: number;
  met_count: number;
  breached_count: number;
  not_measurable_count: number;
  in_progress_count: number;
  missing_or_invalid_count: number;
  compliance_rate: number | null;
  first_response: SLATargetBreakdown;
  resolution: SLATargetBreakdown;
  by_urgency: SLAUrgencyBreakdownItem[];
}

export type KnowledgeDocumentStatus =
  | "PROCESSING"
  | "INDEXED"
  | "PUBLISHED"
  | "FAILED"
  | "ARCHIVED";

export type KnowledgeCategory =
  | "FAQ"
  | "Payments"
  | "Account"
  | "Technical"
  | "Policy"
  | "Other";

export interface KnowledgeDocumentItem {
  id: string;
  title: string;
  description: string | null;
  category: KnowledgeCategory | null;
  original_filename: string;
  mime_type: string;
  file_size: number;
  status: KnowledgeDocumentStatus;
  version: number;
  published_version: number | null;
  chunk_count: number;
  embedding_provider: string | null;
  embedding_model: string | null;
  created_by_id: string;
  created_by_name: string | null;
  created_at: string;
  updated_at: string;
  published_at: string | null;
  error_message: string | null;
}

export interface KnowledgeDocumentListResponse {
  items: KnowledgeDocumentItem[];
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
}

export interface KnowledgeDocumentPreviewResponse {
  id: string;
  title: string;
  status: KnowledgeDocumentStatus;
  version: number;
  chunk_count: number;
  total_characters: number;
  truncated: boolean;
  preview_text: string;
}

export interface UpdateKnowledgeDocumentRequest {
  title: string;
  description?: string | null;
  category?: KnowledgeCategory | null;
}

export interface KnowledgeActionResponse {
  message: string;
  document: KnowledgeDocumentItem;
}

export interface KnowledgeDeleteResponse {
  message: string;
  document_id: string;
}

export interface KnowledgeSearchResultItem {
  document_id: string;
  title: string;
  category: string | null;
  chunk_id: string;
  chunk_index: number;
  page_number: number | null;
  section_title: string | null;
  excerpt: string;
  score: number;
}

export interface KnowledgeSearchResponse {
  query: string;
  total: number;
  embedding_provider: string;
  items: KnowledgeSearchResultItem[];
}

export interface KnowledgeSourceReference {
  document_id: string;
  title: string;
  category: string | null;
  chunk_id: string;
  page_number: number | null;
  section_title: string | null;
  excerpt: string;
  score: number | null;
}

export interface KnowledgeAssistResponse {
  ticket_id: string | null;
  answer: string;
  grounded: boolean;
  insufficient_information: boolean;
  sources: KnowledgeSourceReference[];
  agent_note: string | null;
  provider: string;
  used_fallback: boolean;
  embedding_provider: string;
  reply_language?: string | null;
  reply_language_name?: string | null;
  cross_language_note?: string | null;
}

export interface SupportedLanguageItem {
  code: string;
  name: string;
  native_name: string;
}

export interface SupportedLanguagesResponse {
  languages: SupportedLanguageItem[];
  translation_provider_configured: boolean;
  note: string;
}

export interface LanguageDetectionResponse {
  ticket_id: string;
  language_code: string | null;
  language_name: string | null;
  uncertain: boolean;
  supported: boolean;
  confidence: number | null;
  detected_at: string;
  provider: string;
  note: string | null;
}

export interface TicketTranslationResponse {
  ticket_id: string;
  source_language: string | null;
  source_language_name: string | null;
  target_language: string;
  target_language_name: string;
  translated_text: string;
  uncertain: boolean;
  ambiguity_note: string | null;
  provider: string;
}
