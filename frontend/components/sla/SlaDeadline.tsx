"use client";

import { SLAState } from "@/lib/types";

export function formatMinutesCompact(totalMinutes: number): string {
  const absMinutes = Math.abs(totalMinutes);
  const days = Math.floor(absMinutes / 1440);
  const hours = Math.floor((absMinutes % 1440) / 60);
  const mins = absMinutes % 60;

  const parts: string[] = [];
  if (days > 0) parts.push(`${days}d`);
  if (hours > 0) parts.push(`${hours}h`);
  if (mins > 0 || parts.length === 0) parts.push(`${mins}m`);
  return parts.join(" ");
}

export function formatSlaTimestamp(value: string | null | undefined): string {
  if (!value) return "Not recorded";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return value;
  return date.toLocaleString(undefined, {
    month: "short",
    day: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}

export function SlaDeadline({
  dueAt,
  completedAt,
  state,
  minutesRemaining,
  compact = false,
}: {
  dueAt: string | null | undefined;
  completedAt?: string | null;
  state?: SLAState | null;
  minutesRemaining?: number | null;
  compact?: boolean;
}) {
  if (!dueAt) {
    return <span className="text-xs text-[#667085]">Not set</span>;
  }

  let timingNote: string | null = null;
  if (completedAt) {
    timingNote = `Done ${formatSlaTimestamp(completedAt)}`;
  } else if (typeof minutesRemaining === "number") {
    if (minutesRemaining < 0) {
      timingNote = `Overdue ${formatMinutesCompact(minutesRemaining)}`;
    } else {
      timingNote = `${formatMinutesCompact(minutesRemaining)} left`;
    }
  } else {
    const diffMin = Math.floor((new Date(dueAt).getTime() - Date.now()) / 60000);
    if (!Number.isNaN(diffMin)) {
      if (state === "breached" || diffMin < 0) {
        timingNote = `Overdue ${formatMinutesCompact(diffMin)}`;
      } else {
        timingNote = `${formatMinutesCompact(diffMin)} left`;
      }
    }
  }

  if (compact) {
    return (
      <div className="text-xs leading-tight">
        <div className="font-medium text-[#17212b] tabular-nums">
          {formatSlaTimestamp(dueAt)}
        </div>
        {timingNote && (
          <div
            className={
              state === "breached"
                ? "text-[#B42318]"
                : state === "at_risk"
                ? "text-[#B54708]"
                : "text-[#667085]"
            }
          >
            {timingNote}
          </div>
        )}
      </div>
    );
  }

  return (
    <div className="text-sm">
      <div className="font-medium text-[#17212b] tabular-nums">
        {formatSlaTimestamp(dueAt)}
      </div>
      {timingNote && (
        <div
          className={`mt-0.5 text-xs font-medium tabular-nums ${
            state === "breached"
              ? "text-[#B42318]"
              : state === "at_risk"
              ? "text-[#B54708]"
              : state === "met"
              ? "text-[#067647]"
              : "text-[#667085]"
          }`}
        >
          {timingNote}
        </div>
      )}
    </div>
  );
}
