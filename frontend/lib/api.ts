import {
  AdminAnalyticsOverviewResponse,
  AdminOverviewResponse,
  AdminSLASummaryResponse,
  AdminTicketsListResponse,
  AdminUserActionResponse,
  AdminUsersListResponse,
  AgentAnalyticsOverviewResponse,
  AgentPerformanceResponse,
  AgentTicketsListResponse,
  AgentWorkloadItem,
  AgentWorkloadListResponse,
  AnalyticsFilterState,
  AssignTicketResponse,
  AssignmentFilter,
  AuthMeResponse,
  CategoryDistributionResponse,
  EscalationCheckResult,
  EvaluationSummaryResponse,
  HealthResponse,
  LoginRequest,
  LoginResponse,
  LogoutResponse,
  MarkAllReadResponse,
  NotificationActionResponse,
  NotificationListResponse,
  RecordFirstResponseResult,
  RegisterRequest,
  RegisterResponse,
  ResendOTPRequest,
  ResendOTPResponse,
  SLAPerformanceResponse,
  SLAPoliciesListResponse,
  SLAPolicyItem,
  SampleTicketsResponse,
  StatusDistributionResponse,
  TicketAssignmentHistoryResponse,
  TicketDetailResponse,
  TicketHistoryListResponse,
  TicketSLAOverviewResponse,
  TicketStatus,
  TicketStatusCountsResponse,
  TicketStatusHistoryResponse,
  TicketTrendsResponse,
  TicketUrgency,
  TriageResponse,
  UpdateSLAPolicyRequest,
  UpdateTicketStatusResponse,
  UrgencyDistributionResponse,
  UserRole,
  VerifyEmailRequest,
  VerifyEmailResponse,
} from "./types";

const API_BASE_URL = (
  process.env.NEXT_PUBLIC_API_BASE_URL || "http://localhost:8000"
).replace(/\/$/, "");

let inMemoryCsrfToken: string | null = null;
let unauthorizedHandler: (() => void) | null = null;

export function setCsrfToken(token: string | null): void {
  inMemoryCsrfToken = token;
}

export function registerUnauthorizedHandler(handler: (() => void) | null): void {
  unauthorizedHandler = handler;
}

function readCsrfCookie(): string | null {
  if (typeof document === "undefined") return null;
  const match = document.cookie
    .split("; ")
    .find((row) => row.startsWith("sttc_csrf="));
  if (!match) return null;
  return decodeURIComponent(match.split("=").slice(1).join("="));
}

function getCsrfToken(): string | null {
  return inMemoryCsrfToken || readCsrfCookie();
}

export class ApiError extends Error {
  status: number;
  code?: string;

  constructor(message: string, status = 0, code?: string) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.code = code;
  }
}

async function requestJson<T>(
  path: string,
  options?: RequestInit,
  config?: { skipUnauthorizedHandler?: boolean }
): Promise<T> {
  const url = `${API_BASE_URL}${path}`;
  const method = (options?.method || "GET").toUpperCase();
  const headers: Record<string, string> = {
    "Content-Type": "application/json",
    ...((options?.headers as Record<string, string>) || {}),
  };

  if (!["GET", "HEAD", "OPTIONS"].includes(method)) {
    const csrf = getCsrfToken();
    if (csrf) {
      headers["X-CSRF-Token"] = csrf;
    }
  }

  let response: Response;

  try {
    response = await fetch(url, {
      ...options,
      credentials: "include",
      headers,
    });
  } catch {
    throw new ApiError(
      `Unable to reach the backend API at ${API_BASE_URL}. Confirm the FastAPI server is running.`,
      0
    );
  }

  let data: unknown = null;
  try {
    data = await response.json();
  } catch {
    data = null;
  }

  if (!response.ok) {
    if (
      response.status === 401 &&
      !config?.skipUnauthorizedHandler &&
      unauthorizedHandler
    ) {
      unauthorizedHandler();
    }

    let detailMessage = `Request failed with status ${response.status}.`;
    let errorCode: string | undefined;

    if (data && typeof data === "object" && "detail" in data) {
      const rawDetail = (data as { detail?: unknown }).detail;
      if (typeof rawDetail === "string") {
        detailMessage = rawDetail;
      } else if (rawDetail && typeof rawDetail === "object") {
        const obj = rawDetail as { code?: unknown; message?: unknown };
        if (typeof obj.code === "string") {
          errorCode = obj.code;
        }
        if (typeof obj.message === "string") {
          detailMessage = obj.message;
        }
      }
    }

    throw new ApiError(detailMessage, response.status, errorCode);
  }

  return data as T;
}

export async function fetchHealth(): Promise<HealthResponse> {
  return requestJson<HealthResponse>(
    "/api/v1/health",
    {
      method: "GET",
      cache: "no-store",
    },
    { skipUnauthorizedHandler: true }
  );
}

export async function registerUser(
  payload: RegisterRequest
): Promise<RegisterResponse> {
  return requestJson<RegisterResponse>(
    "/api/v1/auth/register",
    {
      method: "POST",
      body: JSON.stringify(payload),
    },
    { skipUnauthorizedHandler: true }
  );
}

export async function verifyEmailOtp(
  payload: VerifyEmailRequest
): Promise<VerifyEmailResponse> {
  return requestJson<VerifyEmailResponse>(
    "/api/v1/auth/verify-email",
    {
      method: "POST",
      body: JSON.stringify(payload),
    },
    { skipUnauthorizedHandler: true }
  );
}

export async function resendVerificationOtp(
  payload: ResendOTPRequest
): Promise<ResendOTPResponse> {
  return requestJson<ResendOTPResponse>(
    "/api/v1/auth/resend-verification-otp",
    {
      method: "POST",
      body: JSON.stringify(payload),
    },
    { skipUnauthorizedHandler: true }
  );
}

export async function loginUser(payload: LoginRequest): Promise<LoginResponse> {
  const res = await requestJson<LoginResponse>(
    "/api/v1/auth/login",
    {
      method: "POST",
      body: JSON.stringify(payload),
    },
    { skipUnauthorizedHandler: true }
  );
  setCsrfToken(res.csrf_token);
  return res;
}

export async function logoutUser(): Promise<LogoutResponse> {
  try {
    return await requestJson<LogoutResponse>(
      "/api/v1/auth/logout",
      {
        method: "POST",
      },
      { skipUnauthorizedHandler: true }
    );
  } finally {
    setCsrfToken(null);
  }
}

export async function fetchCurrentUser(): Promise<AuthMeResponse> {
  const res = await requestJson<AuthMeResponse>(
    "/api/v1/auth/me",
    {
      method: "GET",
      cache: "no-store",
    },
    { skipUnauthorizedHandler: true }
  );
  setCsrfToken(res.csrf_token);
  return res;
}

export async function triageTicket(
  ticketText: string,
  useKnowledgeBase = false,
  replyLanguage?: string
): Promise<TriageResponse> {
  const payload: {
    ticket_text: string;
    use_knowledge_base: boolean;
    reply_language?: string;
  } = {
    ticket_text: ticketText,
    use_knowledge_base: useKnowledgeBase,
  };
  if (replyLanguage && replyLanguage.trim()) {
    payload.reply_language = replyLanguage.trim();
  }
  return requestJson<TriageResponse>("/api/v1/triage", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function fetchTicketHistory(
  page = 1,
  pageSize = 10,
  status?: TicketStatus | "all"
): Promise<TicketHistoryListResponse> {
  const search = new URLSearchParams({
    page: String(page),
    page_size: String(pageSize),
  });
  if (status && status !== "all") {
    search.set("status", status);
  }
  return requestJson<TicketHistoryListResponse>(
    `/api/v1/tickets?${search.toString()}`,
    {
      method: "GET",
      cache: "no-store",
    }
  );
}

export async function fetchTicketStatusCounts(): Promise<TicketStatusCountsResponse> {
  return requestJson<TicketStatusCountsResponse>("/api/v1/tickets/status-counts", {
    method: "GET",
    cache: "no-store",
  });
}

export async function fetchTicketStatusHistory(
  ticketId: string
): Promise<TicketStatusHistoryResponse> {
  return requestJson<TicketStatusHistoryResponse>(
    `/api/v1/tickets/${encodeURIComponent(ticketId)}/status-history`,
    {
      method: "GET",
      cache: "no-store",
    }
  );
}

export async function updateTicketStatus(
  ticketId: string,
  params: {
    newStatus: TicketStatus;
    note?: string;
    expectedStatus?: TicketStatus;
  }
): Promise<UpdateTicketStatusResponse> {
  return requestJson<UpdateTicketStatusResponse>(
    `/api/v1/tickets/${encodeURIComponent(ticketId)}/status`,
    {
      method: "PATCH",
      body: JSON.stringify({
        new_status: params.newStatus,
        note: params.note?.trim() || undefined,
        expected_status: params.expectedStatus,
      }),
    }
  );
}

export async function fetchTicketById(
  ticketId: string
): Promise<TicketDetailResponse> {
  return requestJson<TicketDetailResponse>(
    `/api/v1/tickets/${encodeURIComponent(ticketId)}`,
    {
      method: "GET",
      cache: "no-store",
    }
  );
}

export async function fetchSampleTickets(): Promise<SampleTicketsResponse> {
  return requestJson<SampleTicketsResponse>("/api/v1/tickets/samples", {
    method: "GET",
    cache: "no-store",
  });
}

export async function fetchEvaluationResults(params?: {
  manualMinutes?: number;
  assistedMinutes?: number;
}): Promise<EvaluationSummaryResponse> {
  const search = new URLSearchParams();
  if (params?.manualMinutes !== undefined) {
    search.set("manual_minutes_per_ticket", String(params.manualMinutes));
  }
  if (params?.assistedMinutes !== undefined) {
    search.set("assisted_minutes_per_ticket", String(params.assistedMinutes));
  }
  const query = search.toString();
  return requestJson<EvaluationSummaryResponse>(
    `/api/v1/evaluation/results${query ? `?${query}` : ""}`,
    {
      method: "GET",
      cache: "no-store",
    }
  );
}

export async function runEvaluation(params?: {
  manualMinutes?: number;
  assistedMinutes?: number;
}): Promise<EvaluationSummaryResponse> {
  return requestJson<EvaluationSummaryResponse>("/api/v1/evaluation/run", {
    method: "POST",
    body: JSON.stringify({
      manual_minutes_per_ticket: params?.manualMinutes ?? 4.0,
      assisted_minutes_per_ticket: params?.assistedMinutes ?? 1.5,
    }),
  });
}

export async function fetchAdminOverview(): Promise<AdminOverviewResponse> {
  return requestJson<AdminOverviewResponse>("/api/v1/admin/overview", {
    method: "GET",
    cache: "no-store",
  });
}

export async function fetchAdminUsers(
  page = 1,
  pageSize = 10
): Promise<AdminUsersListResponse> {
  const search = new URLSearchParams({
    page: String(page),
    page_size: String(pageSize),
  });
  return requestJson<AdminUsersListResponse>(
    `/api/v1/admin/users?${search.toString()}`,
    {
      method: "GET",
      cache: "no-store",
    }
  );
}

export async function updateAdminUserRole(
  userId: string,
  role: UserRole
): Promise<AdminUserActionResponse> {
  return requestJson<AdminUserActionResponse>(
    `/api/v1/admin/users/${encodeURIComponent(userId)}/role`,
    {
      method: "PATCH",
      body: JSON.stringify({ role }),
    }
  );
}

export async function updateAdminUserStatus(
  userId: string,
  isActive: boolean
): Promise<AdminUserActionResponse> {
  return requestJson<AdminUserActionResponse>(
    `/api/v1/admin/users/${encodeURIComponent(userId)}/status`,
    {
      method: "PATCH",
      body: JSON.stringify({ is_active: isActive }),
    }
  );
}

export async function fetchAdminTickets(
  page = 1,
  pageSize = 10,
  filters?: {
    assignment?: AssignmentFilter;
    status?: TicketStatus | "all";
    urgency?: TicketUrgency | "all";
    assignedToId?: string;
    search?: string;
  }
): Promise<AdminTicketsListResponse> {
  const search = new URLSearchParams({
    page: String(page),
    page_size: String(pageSize),
  });
  if (filters?.assignment && filters.assignment !== "all") {
    search.set("assignment", filters.assignment);
  }
  if (filters?.status && filters.status !== "all") {
    search.set("status", filters.status);
  }
  if (filters?.urgency && filters.urgency !== "all") {
    search.set("urgency", filters.urgency);
  }
  if (filters?.assignedToId) {
    search.set("assigned_to_id", filters.assignedToId);
  }
  if (filters?.search && filters.search.trim()) {
    search.set("search", filters.search.trim());
  }
  return requestJson<AdminTicketsListResponse>(
    `/api/v1/admin/tickets?${search.toString()}`,
    {
      method: "GET",
      cache: "no-store",
    }
  );
}

export async function fetchAdminAgentWorkload(): Promise<AgentWorkloadListResponse> {
  return requestJson<AgentWorkloadListResponse>("/api/v1/admin/agents/workload", {
    method: "GET",
    cache: "no-store",
  });
}

export async function assignAdminTicket(
  ticketId: string,
  agentId: string,
  expectedAssignedToId: string | null
): Promise<AssignTicketResponse> {
  return requestJson<AssignTicketResponse>(
    `/api/v1/admin/tickets/${encodeURIComponent(ticketId)}/assign`,
    {
      method: "POST",
      body: JSON.stringify({
        agent_id: agentId,
        expected_assigned_to_id: expectedAssignedToId,
      }),
    }
  );
}

export async function fetchTicketAssignmentHistory(
  ticketId: string
): Promise<TicketAssignmentHistoryResponse> {
  return requestJson<TicketAssignmentHistoryResponse>(
    `/api/v1/admin/tickets/${encodeURIComponent(ticketId)}/assignments`,
    {
      method: "GET",
      cache: "no-store",
    }
  );
}

export async function fetchAgentTickets(
  page = 1,
  pageSize = 10,
  filters?: {
    status?: TicketStatus | "all";
    urgency?: TicketUrgency | "all";
    search?: string;
  }
): Promise<AgentTicketsListResponse> {
  const search = new URLSearchParams({
    page: String(page),
    page_size: String(pageSize),
  });
  if (filters?.status && filters.status !== "all") {
    search.set("status", filters.status);
  }
  if (filters?.urgency && filters.urgency !== "all") {
    search.set("urgency", filters.urgency);
  }
  if (filters?.search && filters.search.trim()) {
    search.set("search", filters.search.trim());
  }
  return requestJson<AgentTicketsListResponse>(
    `/api/v1/agent/tickets?${search.toString()}`,
    {
      method: "GET",
      cache: "no-store",
    }
  );
}

export async function fetchAgentWorkload(): Promise<AgentWorkloadItem> {
  return requestJson<AgentWorkloadItem>("/api/v1/agent/workload", {
    method: "GET",
    cache: "no-store",
  });
}

export async function fetchSlaPolicies(): Promise<SLAPoliciesListResponse> {
  return requestJson<SLAPoliciesListResponse>("/api/v1/sla/policies", {
    method: "GET",
    cache: "no-store",
  });
}

export async function updateSlaPolicy(
  urgency: TicketUrgency,
  payload: UpdateSLAPolicyRequest
): Promise<SLAPolicyItem> {
  return requestJson<SLAPolicyItem>(
    `/api/v1/sla/policies/${encodeURIComponent(urgency)}`,
    {
      method: "PUT",
      body: JSON.stringify(payload),
    }
  );
}

export async function fetchTicketSla(
  ticketId: string
): Promise<TicketSLAOverviewResponse> {
  return requestJson<TicketSLAOverviewResponse>(
    `/api/v1/tickets/${encodeURIComponent(ticketId)}/sla`,
    {
      method: "GET",
      cache: "no-store",
    }
  );
}

export async function recordTicketFirstResponse(
  ticketId: string
): Promise<RecordFirstResponseResult> {
  return requestJson<RecordFirstResponseResult>(
    `/api/v1/tickets/${encodeURIComponent(ticketId)}/first-response`,
    {
      method: "POST",
    }
  );
}

export async function fetchAdminSlaSummary(): Promise<AdminSLASummaryResponse> {
  return requestJson<AdminSLASummaryResponse>("/api/v1/admin/sla/summary", {
    method: "GET",
    cache: "no-store",
  });
}

export async function runAdminSlaCheck(): Promise<EscalationCheckResult> {
  return requestJson<EscalationCheckResult>("/api/v1/admin/sla/check", {
    method: "POST",
  });
}

export async function fetchNotifications(
  page = 1,
  pageSize = 20,
  unreadOnly = false
): Promise<NotificationListResponse> {
  const search = new URLSearchParams({
    page: String(page),
    page_size: String(pageSize),
    unread_only: String(unreadOnly),
  });
  return requestJson<NotificationListResponse>(
    `/api/v1/notifications?${search.toString()}`,
    {
      method: "GET",
      cache: "no-store",
    }
  );
}

export async function markNotificationRead(
  notificationId: string
): Promise<NotificationActionResponse> {
  return requestJson<NotificationActionResponse>(
    `/api/v1/notifications/${encodeURIComponent(notificationId)}/read`,
    {
      method: "PATCH",
    }
  );
}

export async function markAllNotificationsRead(): Promise<MarkAllReadResponse> {
  return requestJson<MarkAllReadResponse>("/api/v1/notifications/read-all", {
    method: "PATCH",
  });
}

function buildAnalyticsSearchParams(
  filters: AnalyticsFilterState,
  options?: { includeAgent?: boolean }
): string {
  const search = new URLSearchParams();
  if (filters.startDate && filters.endDate) {
    search.set("start_date", filters.startDate);
    search.set("end_date", filters.endDate);
  }
  if (filters.category !== "all") {
    search.set("category", filters.category);
  }
  if (filters.urgency !== "all") {
    search.set("urgency", filters.urgency);
  }
  if (filters.status !== "all") {
    search.set("status", filters.status);
  }
  if (options?.includeAgent && filters.agentId) {
    search.set("agent_id", filters.agentId);
  }
  if (filters.groupBy !== "auto") {
    search.set("group_by", filters.groupBy);
  }
  const query = search.toString();
  return query ? `?${query}` : "";
}

export async function fetchAdminAnalyticsOverview(
  filters: AnalyticsFilterState
): Promise<AdminAnalyticsOverviewResponse> {
  const qs = buildAnalyticsSearchParams(filters, { includeAgent: true });
  return requestJson<AdminAnalyticsOverviewResponse>(
    `/api/v1/admin/analytics/overview${qs}`,
    { method: "GET", cache: "no-store" }
  );
}

export async function fetchAdminTicketTrends(
  filters: AnalyticsFilterState
): Promise<TicketTrendsResponse> {
  const qs = buildAnalyticsSearchParams(filters, { includeAgent: true });
  return requestJson<TicketTrendsResponse>(
    `/api/v1/admin/analytics/ticket-trends${qs}`,
    { method: "GET", cache: "no-store" }
  );
}

export async function fetchAdminCategoryDistribution(
  filters: AnalyticsFilterState
): Promise<CategoryDistributionResponse> {
  const qs = buildAnalyticsSearchParams(filters, { includeAgent: true });
  return requestJson<CategoryDistributionResponse>(
    `/api/v1/admin/analytics/category-distribution${qs}`,
    { method: "GET", cache: "no-store" }
  );
}

export async function fetchAdminUrgencyDistribution(
  filters: AnalyticsFilterState
): Promise<UrgencyDistributionResponse> {
  const qs = buildAnalyticsSearchParams(filters, { includeAgent: true });
  return requestJson<UrgencyDistributionResponse>(
    `/api/v1/admin/analytics/urgency-distribution${qs}`,
    { method: "GET", cache: "no-store" }
  );
}

export async function fetchAdminStatusDistribution(
  filters: AnalyticsFilterState
): Promise<StatusDistributionResponse> {
  const qs = buildAnalyticsSearchParams(filters, { includeAgent: true });
  return requestJson<StatusDistributionResponse>(
    `/api/v1/admin/analytics/status-distribution${qs}`,
    { method: "GET", cache: "no-store" }
  );
}

export async function fetchAdminAgentPerformance(
  filters: AnalyticsFilterState
): Promise<AgentPerformanceResponse> {
  const qs = buildAnalyticsSearchParams(filters, { includeAgent: true });
  return requestJson<AgentPerformanceResponse>(
    `/api/v1/admin/analytics/agent-performance${qs}`,
    { method: "GET", cache: "no-store" }
  );
}

export async function fetchAdminSlaPerformance(
  filters: AnalyticsFilterState
): Promise<SLAPerformanceResponse> {
  const qs = buildAnalyticsSearchParams(filters, { includeAgent: true });
  return requestJson<SLAPerformanceResponse>(
    `/api/v1/admin/analytics/sla-performance${qs}`,
    { method: "GET", cache: "no-store" }
  );
}

export async function fetchAgentAnalyticsOverview(
  filters: AnalyticsFilterState
): Promise<AgentAnalyticsOverviewResponse> {
  const qs = buildAnalyticsSearchParams(filters, { includeAgent: false });
  return requestJson<AgentAnalyticsOverviewResponse>(
    `/api/v1/agent/analytics/overview${qs}`,
    { method: "GET", cache: "no-store" }
  );
}

export async function fetchAgentTicketTrends(
  filters: AnalyticsFilterState
): Promise<TicketTrendsResponse> {
  const qs = buildAnalyticsSearchParams(filters, { includeAgent: false });
  return requestJson<TicketTrendsResponse>(
    `/api/v1/agent/analytics/ticket-trends${qs}`,
    { method: "GET", cache: "no-store" }
  );
}

export async function fetchAgentCategoryDistribution(
  filters: AnalyticsFilterState
): Promise<CategoryDistributionResponse> {
  const qs = buildAnalyticsSearchParams(filters, { includeAgent: false });
  return requestJson<CategoryDistributionResponse>(
    `/api/v1/agent/analytics/category-distribution${qs}`,
    { method: "GET", cache: "no-store" }
  );
}

export async function fetchAgentUrgencyDistribution(
  filters: AnalyticsFilterState
): Promise<UrgencyDistributionResponse> {
  const qs = buildAnalyticsSearchParams(filters, { includeAgent: false });
  return requestJson<UrgencyDistributionResponse>(
    `/api/v1/agent/analytics/urgency-distribution${qs}`,
    { method: "GET", cache: "no-store" }
  );
}

export async function fetchAgentStatusDistribution(
  filters: AnalyticsFilterState
): Promise<StatusDistributionResponse> {
  const qs = buildAnalyticsSearchParams(filters, { includeAgent: false });
  return requestJson<StatusDistributionResponse>(
    `/api/v1/agent/analytics/status-distribution${qs}`,
    { method: "GET", cache: "no-store" }
  );
}

export async function fetchAgentSlaPerformance(
  filters: AnalyticsFilterState
): Promise<SLAPerformanceResponse> {
  const qs = buildAnalyticsSearchParams(filters, { includeAgent: false });
  return requestJson<SLAPerformanceResponse>(
    `/api/v1/agent/analytics/sla-performance${qs}`,
    { method: "GET", cache: "no-store" }
  );
}

export async function downloadAnalyticsCsvReport(
  reportPath:
    | "/api/v1/admin/reports/tickets.csv"
    | "/api/v1/admin/reports/distributions.csv"
    | "/api/v1/admin/reports/agents.csv"
    | "/api/v1/admin/reports/sla.csv"
    | "/api/v1/agent/reports/tickets.csv",
  filters: AnalyticsFilterState,
  options?: { includeAgent?: boolean; fallbackFilename?: string }
): Promise<string> {
  const qs = buildAnalyticsSearchParams(filters, {
    includeAgent: options?.includeAgent ?? false,
  });
  const url = `${API_BASE_URL}${reportPath}${qs}`;

  let response: Response;
  try {
    response = await fetch(url, {
      method: "GET",
      credentials: "include",
      cache: "no-store",
    });
  } catch {
    throw new ApiError(
      `Unable to reach the backend API at ${API_BASE_URL}. Confirm the FastAPI server is running.`,
      0
    );
  }

  if (!response.ok) {
    if (response.status === 401 && unauthorizedHandler) {
      unauthorizedHandler();
    }
    let message = `Failed to export CSV report (status ${response.status}).`;
    try {
      const errData = (await response.json()) as { detail?: unknown };
      if (typeof errData?.detail === "string") {
        message = errData.detail;
      } else if (
        errData?.detail &&
        typeof errData.detail === "object" &&
        "message" in errData.detail &&
        typeof (errData.detail as { message?: unknown }).message === "string"
      ) {
        message = (errData.detail as { message: string }).message;
      }
    } catch {
      // ignore non-JSON error body
    }
    throw new ApiError(message, response.status);
  }

  const blob = await response.blob();
  const disposition = response.headers.get("Content-Disposition") || "";
  const filenameMatch = disposition.match(/filename="([^"]+)"/i);
  const filename =
    filenameMatch?.[1] || options?.fallbackFilename || "analytics-report.csv";

  const objectUrl = URL.createObjectURL(blob);
  try {
    const anchor = document.createElement("a");
    anchor.href = objectUrl;
    anchor.download = filename;
    document.body.appendChild(anchor);
    anchor.click();
    anchor.remove();
  } finally {
    URL.revokeObjectURL(objectUrl);
  }
  return filename;
}

async function requestFormDataJson<T>(
  path: string,
  formData: FormData
): Promise<T> {
  const url = `${API_BASE_URL}${path}`;
  const headers: Record<string, string> = {};
  const csrf = getCsrfToken();
  if (csrf) {
    headers["X-CSRF-Token"] = csrf;
  }

  let response: Response;
  try {
    response = await fetch(url, {
      method: "POST",
      headers,
      body: formData,
      credentials: "include",
      cache: "no-store",
    });
  } catch {
    throw new ApiError(
      `Unable to reach the backend API at ${API_BASE_URL}. Confirm the FastAPI server is running.`,
      0
    );
  }

  const contentType = response.headers.get("content-type") || "";
  const isJson = contentType.includes("application/json");
  const payload = isJson ? await response.json().catch(() => null) : null;

  if (!response.ok) {
    if (response.status === 401 && unauthorizedHandler) {
      unauthorizedHandler();
    }
    let message = `Request failed with status ${response.status}.`;
    const detail = payload?.detail;
    if (typeof detail === "string") {
      message = detail;
    } else if (
      detail &&
      typeof detail === "object" &&
      "message" in detail &&
      typeof (detail as { message?: unknown }).message === "string"
    ) {
      message = (detail as { message: string }).message;
    }
    throw new ApiError(message, response.status, payload);
  }

  return payload as T;
}

export async function uploadKnowledgeDocument(params: {
  file: File;
  title: string;
  description?: string;
  category?: import("./types").KnowledgeCategory | "";
}): Promise<import("./types").KnowledgeActionResponse> {
  const formData = new FormData();
  formData.append("file", params.file);
  formData.append("title", params.title.trim());
  if (params.description && params.description.trim()) {
    formData.append("description", params.description.trim());
  }
  if (params.category) {
    formData.append("category", params.category);
  }
  return requestFormDataJson<import("./types").KnowledgeActionResponse>(
    "/api/v1/knowledge/documents",
    formData
  );
}

export async function fetchKnowledgeDocuments(params: {
  page?: number;
  pageSize?: number;
  status?: import("./types").KnowledgeDocumentStatus | "";
  category?: import("./types").KnowledgeCategory | "";
  search?: string;
}): Promise<import("./types").KnowledgeDocumentListResponse> {
  const query = new URLSearchParams();
  query.set("page", String(params.page ?? 1));
  query.set("page_size", String(params.pageSize ?? 10));
  if (params.status) query.set("status", params.status);
  if (params.category) query.set("category", params.category);
  if (params.search && params.search.trim()) {
    query.set("search", params.search.trim());
  }
  return requestJson<import("./types").KnowledgeDocumentListResponse>(
    `/api/v1/knowledge/documents?${query.toString()}`
  );
}

export async function fetchKnowledgeDocumentPreview(
  documentId: string
): Promise<import("./types").KnowledgeDocumentPreviewResponse> {
  return requestJson<import("./types").KnowledgeDocumentPreviewResponse>(
    `/api/v1/knowledge/documents/${encodeURIComponent(documentId)}/preview`
  );
}

export async function updateKnowledgeDocument(
  documentId: string,
  payload: import("./types").UpdateKnowledgeDocumentRequest
): Promise<import("./types").KnowledgeActionResponse> {
  return requestJson<import("./types").KnowledgeActionResponse>(
    `/api/v1/knowledge/documents/${encodeURIComponent(documentId)}`,
    {
      method: "PATCH",
      body: JSON.stringify(payload),
    }
  );
}

export async function publishKnowledgeDocument(
  documentId: string
): Promise<import("./types").KnowledgeActionResponse> {
  return requestJson<import("./types").KnowledgeActionResponse>(
    `/api/v1/knowledge/documents/${encodeURIComponent(documentId)}/publish`,
    { method: "POST" }
  );
}

export async function archiveKnowledgeDocument(
  documentId: string
): Promise<import("./types").KnowledgeActionResponse> {
  return requestJson<import("./types").KnowledgeActionResponse>(
    `/api/v1/knowledge/documents/${encodeURIComponent(documentId)}/archive`,
    { method: "POST" }
  );
}

export async function reindexKnowledgeDocument(
  documentId: string
): Promise<import("./types").KnowledgeActionResponse> {
  return requestJson<import("./types").KnowledgeActionResponse>(
    `/api/v1/knowledge/documents/${encodeURIComponent(documentId)}/reindex`,
    { method: "POST" }
  );
}

export async function deleteKnowledgeDocument(
  documentId: string
): Promise<import("./types").KnowledgeDeleteResponse> {
  return requestJson<import("./types").KnowledgeDeleteResponse>(
    `/api/v1/knowledge/documents/${encodeURIComponent(documentId)}`,
    { method: "DELETE" }
  );
}

export async function searchKnowledgeBase(params: {
  q: string;
  category?: import("./types").KnowledgeCategory | "";
  limit?: number;
}): Promise<import("./types").KnowledgeSearchResponse> {
  const query = new URLSearchParams();
  query.set("q", params.q.trim());
  if (params.category) query.set("category", params.category);
  if (params.limit) query.set("limit", String(params.limit));
  return requestJson<import("./types").KnowledgeSearchResponse>(
    `/api/v1/knowledge/search?${query.toString()}`
  );
}

export async function assistTicketWithKnowledge(
  ticketId: string,
  options?: { replyLanguage?: string; useKnowledgeBase?: boolean }
): Promise<import("./types").KnowledgeAssistResponse> {
  const body =
    options && (options.replyLanguage || options.useKnowledgeBase !== undefined)
      ? JSON.stringify({
          ...(options.replyLanguage
            ? { reply_language: options.replyLanguage }
            : {}),
          ...(options.useKnowledgeBase !== undefined
            ? { use_knowledge_base: options.useKnowledgeBase }
            : {}),
        })
      : undefined;

  return requestJson<import("./types").KnowledgeAssistResponse>(
    `/api/v1/tickets/${encodeURIComponent(ticketId)}/ai/knowledge-assist`,
    {
      method: "POST",
      ...(body ? { body } : {}),
    }
  );
}

export async function fetchSupportedLanguages(): Promise<
  import("./types").SupportedLanguagesResponse
> {
  return requestJson<import("./types").SupportedLanguagesResponse>(
    "/api/v1/languages"
  );
}

export async function detectTicketLanguage(
  ticketId: string
): Promise<import("./types").LanguageDetectionResponse> {
  return requestJson<import("./types").LanguageDetectionResponse>(
    `/api/v1/tickets/${encodeURIComponent(ticketId)}/detect-language`,
    { method: "POST" }
  );
}

export async function translateTicket(
  ticketId: string,
  payload: { target_language: string; source_language?: string }
): Promise<import("./types").TicketTranslationResponse> {
  return requestJson<import("./types").TicketTranslationResponse>(
    `/api/v1/tickets/${encodeURIComponent(ticketId)}/translate`,
    {
      method: "POST",
      body: JSON.stringify(payload),
    }
  );
}

// ---------------------------------------------------------------------------
// Day 11: Customer Feedback & Internal AI Quality APIs
// ---------------------------------------------------------------------------

export async function fetchTicketFeedback(
  ticketId: string
): Promise<import("./types").TicketFeedbackOverviewResponse> {
  return requestJson<import("./types").TicketFeedbackOverviewResponse>(
    `/api/v1/tickets/${encodeURIComponent(ticketId)}/feedback`,
    { method: "GET", cache: "no-store" }
  );
}

export async function generateFeedbackLink(
  ticketId: string
): Promise<import("./types").GenerateFeedbackLinkResponse> {
  return requestJson<import("./types").GenerateFeedbackLinkResponse>(
    `/api/v1/tickets/${encodeURIComponent(ticketId)}/feedback-link`,
    { method: "POST" }
  );
}

export async function revokeFeedbackLink(
  ticketId: string
): Promise<import("./types").RevokeFeedbackLinkResponse> {
  return requestJson<import("./types").RevokeFeedbackLinkResponse>(
    `/api/v1/tickets/${encodeURIComponent(ticketId)}/feedback-link`,
    { method: "DELETE" }
  );
}

export async function fetchPublicFeedbackState(
  token: string
): Promise<import("./types").PublicFeedbackFormStateResponse> {
  return requestJson<import("./types").PublicFeedbackFormStateResponse>(
    `/api/v1/public/feedback/${encodeURIComponent(token)}`,
    { method: "GET", cache: "no-store" },
    { skipUnauthorizedHandler: true }
  );
}

export async function submitPublicFeedback(
  token: string,
  payload: { rating: number; comment?: string }
): Promise<import("./types").SubmitPublicFeedbackResponse> {
  return requestJson<import("./types").SubmitPublicFeedbackResponse>(
    `/api/v1/public/feedback/${encodeURIComponent(token)}`,
    {
      method: "POST",
      body: JSON.stringify(payload),
    },
    { skipUnauthorizedHandler: true }
  );
}

export async function fetchTicketAIOutputs(
  ticketId: string
): Promise<import("./types").TicketAIOutputsResponse> {
  return requestJson<import("./types").TicketAIOutputsResponse>(
    `/api/v1/tickets/${encodeURIComponent(ticketId)}/ai-outputs`,
    { method: "GET", cache: "no-store" }
  );
}

export async function submitAIUsageReview(
  ticketId: string,
  outputId: string,
  payload: {
    usage_outcome: import("./types").UsageOutcome;
    usefulness_rating?: number;
    reason?: string;
  }
): Promise<import("./types").AIOutputReviewItem> {
  return requestJson<import("./types").AIOutputReviewItem>(
    `/api/v1/tickets/${encodeURIComponent(ticketId)}/ai-outputs/${encodeURIComponent(outputId)}/usage-review`,
    {
      method: "POST",
      body: JSON.stringify(payload),
    }
  );
}

export async function submitAITriageReview(
  ticketId: string,
  outputId: string,
  payload: {
    category_correct: import("./types").CorrectnessAssessment;
    urgency_correct: import("./types").CorrectnessAssessment;
    reason?: string;
  }
): Promise<import("./types").AIOutputReviewItem> {
  return requestJson<import("./types").AIOutputReviewItem>(
    `/api/v1/tickets/${encodeURIComponent(ticketId)}/ai-outputs/${encodeURIComponent(outputId)}/triage-review`,
    {
      method: "POST",
      body: JSON.stringify(payload),
    }
  );
}

export async function submitAIQualityReview(
  ticketId: string,
  outputId: string,
  payload: {
    relevance_rating: number;
    factual_correctness_rating: number;
    grounding_rating?: number;
    tone_clarity_rating: number;
    policy_safety_rating: number;
    overall_decision: import("./types").QualityDecision;
    reviewer_notes?: string;
  }
): Promise<import("./types").AIOutputReviewItem> {
  return requestJson<import("./types").AIOutputReviewItem>(
    `/api/v1/tickets/${encodeURIComponent(ticketId)}/ai-outputs/${encodeURIComponent(outputId)}/quality-review`,
    {
      method: "POST",
      body: JSON.stringify(payload),
    }
  );
}

export async function fetchAIOutputReviews(
  ticketId: string,
  outputId: string
): Promise<import("./types").AIOutputReviewsResponse> {
  return requestJson<import("./types").AIOutputReviewsResponse>(
    `/api/v1/tickets/${encodeURIComponent(ticketId)}/ai-outputs/${encodeURIComponent(outputId)}/reviews`,
    { method: "GET", cache: "no-store" }
  );
}

function appendFeedbackAnalyticsParams(
  baseQueryString: string,
  extra?: {
    language?: string;
    provider?: string;
    reviewType?: import("./types").ReviewType | "";
  }
): string {
  if (!extra) return baseQueryString;
  const params = new URLSearchParams(
    baseQueryString.startsWith("?") ? baseQueryString.slice(1) : baseQueryString
  );
  if (extra.language && extra.language.trim()) {
    params.set("language", extra.language.trim());
  }
  if (extra.provider && extra.provider.trim()) {
    params.set("provider", extra.provider.trim());
  }
  if (extra.reviewType) {
    params.set("review_type", extra.reviewType);
  }
  const qs = params.toString();
  return qs ? `?${qs}` : "";
}

export async function fetchAdminFeedbackQualityAnalytics(
  filters: AnalyticsFilterState,
  extra?: {
    language?: string;
    provider?: string;
    reviewType?: import("./types").ReviewType | "";
  }
): Promise<import("./types").FeedbackQualityAnalyticsResponse> {
  const baseQs = buildAnalyticsSearchParams(filters, { includeAgent: true });
  const qs = appendFeedbackAnalyticsParams(baseQs, extra);
  return requestJson<import("./types").FeedbackQualityAnalyticsResponse>(
    `/api/v1/admin/analytics/feedback-quality${qs}`,
    { method: "GET", cache: "no-store" }
  );
}

export async function fetchAgentFeedbackQualityAnalytics(
  filters: AnalyticsFilterState,
  extra?: {
    language?: string;
    provider?: string;
    reviewType?: import("./types").ReviewType | "";
  }
): Promise<import("./types").FeedbackQualityAnalyticsResponse> {
  const baseQs = buildAnalyticsSearchParams(filters, { includeAgent: false });
  const qs = appendFeedbackAnalyticsParams(baseQs, extra);
  return requestJson<import("./types").FeedbackQualityAnalyticsResponse>(
    `/api/v1/agent/analytics/feedback-quality${qs}`,
    { method: "GET", cache: "no-store" }
  );
}

export async function fetchTicketActivity(
  ticketId: string,
  options?: {
    category?: import("./types").ActivityCategoryFilter;
    sort?: "asc" | "desc";
    page?: number;
    pageSize?: number;
  }
): Promise<import("./types").TicketActivityResponse> {
  const params = new URLSearchParams();
  if (options?.category) params.set("category", options.category);
  if (options?.sort) params.set("sort", options.sort);
  params.set("page", String(options?.page ?? 1));
  params.set("page_size", String(options?.pageSize ?? 15));
  return requestJson<import("./types").TicketActivityResponse>(
    `/api/v1/tickets/${encodeURIComponent(ticketId)}/activity?${params.toString()}`,
    { method: "GET", cache: "no-store" }
  );
}

export async function fetchTicketAIGenerations(
  ticketId: string,
  options?: {
    page?: number;
    pageSize?: number;
    outputType?: import("./types").AIGenerationOutputType;
    status?: import("./types").AIGenerationStatus;
  }
): Promise<import("./types").TicketAIGenerationsResponse> {
  const params = new URLSearchParams();
  params.set("page", String(options?.page ?? 1));
  params.set("page_size", String(options?.pageSize ?? 25));
  if (options?.outputType) params.set("output_type", options.outputType);
  if (options?.status) params.set("status", options.status);
  return requestJson<import("./types").TicketAIGenerationsResponse>(
    `/api/v1/tickets/${encodeURIComponent(ticketId)}/ai-generations?${params.toString()}`,
    { method: "GET", cache: "no-store" }
  );
}

export async function fetchAIGenerationDetail(
  generationId: string
): Promise<import("./types").AIGenerationItem> {
  return requestJson<import("./types").AIGenerationItem>(
    `/api/v1/ai-generations/${encodeURIComponent(generationId)}`,
    { method: "GET", cache: "no-store" }
  );
}

export async function fetchAIGenerationSources(
  generationId: string
): Promise<import("./types").AIGenerationSourcesResponse> {
  return requestJson<import("./types").AIGenerationSourcesResponse>(
    `/api/v1/ai-generations/${encodeURIComponent(generationId)}/sources`,
    { method: "GET", cache: "no-store" }
  );
}

function appendGovernanceParams(
  baseQueryString: string,
  extra?: {
    outputType?: import("./types").AIGenerationOutputType | "";
    provider?: string;
    language?: string;
    ragEnabled?: "true" | "false" | "";
    status?: import("./types").AIGenerationStatus | "";
  }
): string {
  if (!extra) return baseQueryString;
  const params = new URLSearchParams(
    baseQueryString.startsWith("?") ? baseQueryString.slice(1) : baseQueryString
  );
  if (extra.outputType) params.set("output_type", extra.outputType);
  if (extra.provider && extra.provider.trim()) {
    params.set("provider", extra.provider.trim());
  }
  if (extra.language && extra.language.trim()) {
    params.set("language", extra.language.trim());
  }
  if (extra.ragEnabled === "true" || extra.ragEnabled === "false") {
    params.set("rag_enabled", extra.ragEnabled);
  }
  if (extra.status) params.set("generation_status", extra.status);
  const qs = params.toString();
  return qs ? `?${qs}` : "";
}

export async function fetchAdminAIGovernanceAnalytics(
  filters: AnalyticsFilterState,
  extra?: {
    outputType?: import("./types").AIGenerationOutputType | "";
    provider?: string;
    language?: string;
    ragEnabled?: "true" | "false" | "";
    status?: import("./types").AIGenerationStatus | "";
  }
): Promise<import("./types").AIGovernanceResponse> {
  const baseQs = buildAnalyticsSearchParams(filters, { includeAgent: true });
  const qs = appendGovernanceParams(baseQs, extra);
  return requestJson<import("./types").AIGovernanceResponse>(
    `/api/v1/admin/analytics/ai-governance${qs}`,
    { method: "GET", cache: "no-store" }
  );
}

export async function downloadAIGovernanceCsv(
  filters: AnalyticsFilterState,
  extra?: {
    outputType?: import("./types").AIGenerationOutputType | "";
    provider?: string;
    language?: string;
    ragEnabled?: "true" | "false" | "";
    status?: import("./types").AIGenerationStatus | "";
  }
): Promise<string> {
  const baseQs = buildAnalyticsSearchParams(filters, { includeAgent: true });
  const qs = appendGovernanceParams(baseQs, extra);
  const url = `${API_BASE_URL}/api/v1/admin/analytics/ai-governance/export${qs}`;

  let response: Response;
  try {
    response = await fetch(url, {
      method: "GET",
      credentials: "include",
      cache: "no-store",
    });
  } catch {
    throw new ApiError(
      `Unable to reach the backend API at ${API_BASE_URL}. Confirm the FastAPI server is running.`,
      0
    );
  }

  if (!response.ok) {
    if (response.status === 401 && unauthorizedHandler) {
      unauthorizedHandler();
    }
    let message = `Failed to export AI governance CSV (status ${response.status}).`;
    try {
      const errData = (await response.json()) as { detail?: unknown };
      if (typeof errData?.detail === "string") {
        message = errData.detail;
      }
    } catch {
      // ignore non-JSON body
    }
    throw new ApiError(message, response.status);
  }

  const blob = await response.blob();
  const disposition = response.headers.get("Content-Disposition") || "";
  const filenameMatch = disposition.match(/filename="([^"]+)"/i);
  const filename = filenameMatch?.[1] || "ai-governance-audit.csv";

  const objectUrl = URL.createObjectURL(blob);
  try {
    const anchor = document.createElement("a");
    anchor.href = objectUrl;
    anchor.download = filename;
    document.body.appendChild(anchor);
    anchor.click();
    anchor.remove();
  } finally {
    URL.revokeObjectURL(objectUrl);
  }
  return filename;
}
