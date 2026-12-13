import { AnalyticsDatePreset, AnalyticsFilterState } from "@/lib/types";

export const MAX_CUSTOM_RANGE_DAYS = 365;

export function formatUtcDateInput(dateObj: Date): string {
  const year = dateObj.getUTCFullYear();
  const month = String(dateObj.getUTCMonth() + 1).padStart(2, "0");
  const day = String(dateObj.getUTCDate()).padStart(2, "0");
  return `${year}-${month}-${day}`;
}

export function getUtcDateRangeForPreset(
  preset: Exclude<AnalyticsDatePreset, "custom">,
  now = new Date()
): { startDate: string; endDate: string } {
  const endUtc = new Date(
    Date.UTC(now.getUTCFullYear(), now.getUTCMonth(), now.getUTCDate())
  );
  const daysBack = preset === "7d" ? 6 : preset === "90d" ? 89 : 29;
  const startUtc = new Date(endUtc);
  startUtc.setUTCDate(startUtc.getUTCDate() - daysBack);
  return {
    startDate: formatUtcDateInput(startUtc),
    endDate: formatUtcDateInput(endUtc),
  };
}

export function createDefaultAnalyticsFilters(): AnalyticsFilterState {
  const { startDate, endDate } = getUtcDateRangeForPreset("30d");
  return {
    preset: "30d",
    startDate,
    endDate,
    category: "all",
    urgency: "all",
    status: "all",
    agentId: "",
    groupBy: "auto",
  };
}

export function validateDateRange(
  startDate: string,
  endDate: string
): string | null {
  if (!startDate || !endDate) {
    return "Select both a start date and an end date.";
  }
  const startMs = Date.parse(`${startDate}T00:00:00Z`);
  const endMs = Date.parse(`${endDate}T00:00:00Z`);
  if (Number.isNaN(startMs) || Number.isNaN(endMs)) {
    return "Enter valid dates in YYYY-MM-DD format.";
  }
  if (startMs > endMs) {
    return "Start date cannot be after end date.";
  }
  const diffDays = Math.round((endMs - startMs) / 86400000);
  if (diffDays > MAX_CUSTOM_RANGE_DAYS) {
    return `Custom date ranges cannot exceed ${MAX_CUSTOM_RANGE_DAYS + 1} days (${MAX_CUSTOM_RANGE_DAYS}-day span).`;
  }
  return null;
}

export function formatDurationSeconds(seconds: number | null): string {
  if (seconds === null || Number.isNaN(seconds)) {
    return "N/A";
  }
  const rounded = Math.max(0, Math.round(seconds));
  if (rounded < 60) {
    return `${rounded}s`;
  }
  const totalMinutes = Math.round(rounded / 60);
  if (totalMinutes < 60) {
    return `${totalMinutes}m`;
  }
  const hours = Math.floor(totalMinutes / 60);
  const minutes = totalMinutes % 60;
  if (hours < 24) {
    return minutes > 0 ? `${hours}h ${minutes}m` : `${hours}h`;
  }
  const days = Math.floor(hours / 24);
  const remHours = hours % 24;
  return remHours > 0 ? `${days}d ${remHours}h` : `${days}d`;
}

export function formatComplianceRate(rate: number | null): string {
  if (rate === null || Number.isNaN(rate)) {
    return "N/A";
  }
  return `${rate.toFixed(1)}%`;
}
