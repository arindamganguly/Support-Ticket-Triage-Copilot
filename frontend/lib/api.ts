import {
  EvaluationSummaryResponse,
  HealthResponse,
  SampleTicketsResponse,
  TicketDetailResponse,
  TicketHistoryListResponse,
  TriageResponse,
} from "./types";

const API_BASE_URL = (
  process.env.NEXT_PUBLIC_API_BASE_URL || "http://localhost:8000"
).replace(/\/$/, "");

export class ApiError extends Error {
  status: number;

  constructor(message: string, status = 0) {
    super(message);
    this.name = "ApiError";
    this.status = status;
  }
}

async function requestJson<T>(
  path: string,
  options?: RequestInit
): Promise<T> {
  const url = `${API_BASE_URL}${path}`;
  let response: Response;

  try {
    response = await fetch(url, {
      ...options,
      headers: {
        "Content-Type": "application/json",
        ...(options?.headers || {}),
      },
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
    const detail =
      data &&
      typeof data === "object" &&
      "detail" in data &&
      typeof (data as { detail?: unknown }).detail === "string"
        ? (data as { detail: string }).detail
        : `Request failed with status ${response.status}.`;
    throw new ApiError(detail, response.status);
  }

  return data as T;
}

export async function fetchHealth(): Promise<HealthResponse> {
  return requestJson<HealthResponse>("/api/v1/health", {
    method: "GET",
    cache: "no-store",
  });
}

export async function triageTicket(
  ticketText: string
): Promise<TriageResponse> {
  return requestJson<TriageResponse>("/api/v1/triage", {
    method: "POST",
    body: JSON.stringify({ ticket_text: ticketText }),
  });
}

export async function fetchTicketHistory(
  page = 1,
  pageSize = 10
): Promise<TicketHistoryListResponse> {
  const search = new URLSearchParams({
    page: String(page),
    page_size: String(pageSize),
  });
  return requestJson<TicketHistoryListResponse>(
    `/api/v1/tickets?${search.toString()}`,
    {
      method: "GET",
      cache: "no-store",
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
