"use client";

import { useMemo, useState } from "react";
import {
  AlertCircle,
  CheckCircle2,
  Clock,
  Info,
  Loader2,
  Play,
  ShieldAlert,
  XCircle,
} from "lucide-react";
import { EvaluationSummaryResponse } from "@/lib/types";
import { TopicBadge, UrgencyBadge } from "./urgency-badge";

interface EvaluationSummaryProps {
  summary: EvaluationSummaryResponse | null;
  loading: boolean;
  running: boolean;
  error: string | null;
  manualMinutes: number;
  assistedMinutes: number;
  onManualMinutesChange: (val: number) => void;
  onAssistedMinutesChange: (val: number) => void;
  onRunEvaluation: () => void;
}

function formatPct(value: number): string {
  return `${(value * 100).toFixed(1)}%`;
}

export function EvaluationSummary({
  summary,
  loading,
  running,
  error,
  manualMinutes,
  assistedMinutes,
  onManualMinutesChange,
  onAssistedMinutesChange,
  onRunEvaluation,
}: EvaluationSummaryProps) {
  const [filterMode, setFilterMode] = useState<"all" | "matched" | "mismatched">(
    "all"
  );

  const filteredResults = useMemo(() => {
    if (!summary) return [];
    if (filterMode === "matched") {
      return summary.results.filter((r) => r.exact_match);
    }
    if (filterMode === "mismatched") {
      return summary.results.filter((r) => !r.exact_match);
    }
    return summary.results;
  }, [summary, filterMode]);

  const totalTickets = summary?.total_tickets ?? 0;
  const computedTimeSaved = useMemo(() => {
    const perTicket = manualMinutes - assistedMinutes;
    return Math.round(perTicket * totalTickets * 10) / 10;
  }, [manualMinutes, assistedMinutes, totalTickets]);

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-4 rounded-xl border border-slate-200 bg-white p-5 shadow-xs sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-xl font-semibold tracking-tight text-slate-900">
            Dataset Evaluation
          </h1>
          <p className="mt-1 text-sm text-slate-600">
            Compare actual triage predictions against expected labels across the
            synthetic evaluation dataset.
          </p>
        </div>

        <button
          type="button"
          onClick={onRunEvaluation}
          disabled={running || loading}
          className="inline-flex items-center justify-center gap-2 rounded-lg bg-blue-600 px-4 py-2.5 text-sm font-semibold text-white shadow-xs transition-colors hover:bg-blue-700 focus:outline-none focus:ring-2 focus:ring-blue-600 focus:ring-offset-2 disabled:cursor-not-allowed disabled:opacity-60"
        >
          {running ? (
            <>
              <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
              <span>Running Evaluation…</span>
            </>
          ) : (
            <>
              <Play className="h-4 w-4" aria-hidden="true" />
              <span>Run Evaluation</span>
            </>
          )}
        </button>
      </div>

      {error && (
        <div
          role="alert"
          className="flex items-start gap-2.5 rounded-xl border border-rose-200 bg-rose-50 p-4 text-sm text-rose-900"
        >
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-rose-700" />
          <span>{error}</span>
        </div>
      )}

      {loading && !summary ? (
        <div className="rounded-xl border border-slate-200 bg-white p-8 text-center text-sm text-slate-600 shadow-xs">
          <Loader2 className="mx-auto h-6 w-6 animate-spin text-blue-600" />
          <p className="mt-2">
            Running evaluation on the labeled synthetic dataset…
          </p>
        </div>
      ) : summary ? (
        <>
          {summary.used_fallback_any && (
            <div
              role="status"
              className="flex items-start gap-2.5 rounded-xl border border-amber-200 bg-amber-50 p-4 text-xs text-amber-900"
            >
              <Info className="mt-0.5 h-4 w-4 shrink-0 text-amber-700" />
              <div>
                <p className="font-semibold">
                  Evaluation includes Deterministic Demo Fallback predictions (
                  {summary.fallback_count} / {summary.total_tickets})
                </p>
                <p className="mt-0.5 text-amber-800">
                  Configure a valid LLM API key on the backend to benchmark live
                  model performance.
                </p>
              </div>
            </div>
          )}

          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-5">
            <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-xs">
              <p className="text-xs font-medium text-slate-500">
                Evaluated Tickets
              </p>
              <p className="mt-2 text-2xl font-semibold tabular-nums text-slate-900">
                {summary.total_tickets}
              </p>
              <p className="mt-1 text-xs text-slate-500">
                Provider: {summary.provider}
              </p>
            </div>

            <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-xs">
              <p className="text-xs font-medium text-slate-500">
                Topic Accuracy
              </p>
              <p className="mt-2 text-2xl font-semibold tabular-nums text-slate-900">
                {formatPct(summary.topic_accuracy)}
              </p>
              <p className="mt-1 text-xs tabular-nums text-slate-500">
                {summary.topic_correct} / {summary.total_tickets} correct
              </p>
            </div>

            <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-xs">
              <p className="text-xs font-medium text-slate-500">
                Urgency Accuracy
              </p>
              <p className="mt-2 text-2xl font-semibold tabular-nums text-slate-900">
                {formatPct(summary.urgency_accuracy)}
              </p>
              <p className="mt-1 text-xs tabular-nums text-slate-500">
                {summary.urgency_correct} / {summary.total_tickets} correct
              </p>
            </div>

            <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-xs">
              <p className="text-xs font-medium text-slate-500">
                Exact-Match Accuracy
              </p>
              <p className="mt-2 text-2xl font-semibold tabular-nums text-slate-900">
                {formatPct(summary.exact_match_accuracy)}
              </p>
              <p className="mt-1 text-xs tabular-nums text-slate-500">
                {summary.exact_match_correct} / {summary.total_tickets} both
                correct
              </p>
            </div>

            <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-xs">
              <p className="text-xs font-medium text-slate-500">
                Fallback Rate
              </p>
              <p className="mt-2 text-2xl font-semibold tabular-nums text-slate-900">
                {formatPct(summary.fallback_rate)}
              </p>
              <p className="mt-1 text-xs tabular-nums text-slate-500">
                {summary.fallback_count} / {summary.total_tickets} via fallback
              </p>
            </div>
          </div>

          <section
            aria-labelledby="time-saved-heading"
            className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs"
          >
            <div className="flex flex-col gap-4 lg:flex-row lg:items-center lg:justify-between">
              <div>
                <h2
                  id="time-saved-heading"
                  className="flex items-center gap-2 text-base font-semibold text-slate-900"
                >
                  <Clock className="h-4 w-4 text-blue-600" aria-hidden="true" />
                  <span>Estimated Time Saved (Assumption-Based)</span>
                </h2>
                <p className="mt-1 text-xs text-slate-600">
                  Adjust the handling-time assumptions below. This figure is an
                  illustrative estimate for {summary.total_tickets} tickets, not
                  a measured production result.
                </p>
              </div>

              <div className="flex flex-wrap items-end gap-4">
                <div>
                  <label
                    htmlFor="manual-minutes"
                    className="block text-xs font-medium text-slate-700"
                  >
                    Manual (min/ticket)
                  </label>
                  <input
                    id="manual-minutes"
                    type="number"
                    min={0.5}
                    max={60}
                    step={0.5}
                    value={manualMinutes}
                    onChange={(e) => {
                      const val = parseFloat(e.target.value);
                      if (!Number.isNaN(val) && val >= 0) {
                        onManualMinutesChange(val);
                      }
                    }}
                    className="mt-1 w-28 rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-sm tabular-nums text-slate-900 focus:border-blue-600 focus:outline-none focus:ring-2 focus:ring-blue-600/20"
                  />
                </div>

                <div>
                  <label
                    htmlFor="assisted-minutes"
                    className="block text-xs font-medium text-slate-700"
                  >
                    Copilot-assisted (min/ticket)
                  </label>
                  <input
                    id="assisted-minutes"
                    type="number"
                    min={0}
                    max={60}
                    step={0.5}
                    value={assistedMinutes}
                    onChange={(e) => {
                      const val = parseFloat(e.target.value);
                      if (!Number.isNaN(val) && val >= 0) {
                        onAssistedMinutesChange(val);
                      }
                    }}
                    className="mt-1 w-28 rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-sm tabular-nums text-slate-900 focus:border-blue-600 focus:outline-none focus:ring-2 focus:ring-blue-600/20"
                  />
                </div>

                <div className="rounded-lg border border-blue-200 bg-blue-50 px-4 py-2">
                  <p className="text-[11px] font-medium uppercase tracking-wide text-blue-800">
                    Estimated Savings
                  </p>
                  <p className="text-lg font-semibold tabular-nums text-blue-950">
                    {computedTimeSaved} mins
                  </p>
                </div>
              </div>
            </div>
          </section>

          <section
            aria-labelledby="per-ticket-heading"
            className="rounded-xl border border-slate-200 bg-white shadow-xs"
          >
            <div className="flex flex-col gap-3 border-b border-slate-200 px-5 py-4 sm:flex-row sm:items-center sm:justify-between">
              <div>
                <h2
                  id="per-ticket-heading"
                  className="text-base font-semibold text-slate-900"
                >
                  Per-Ticket Comparison ({filteredResults.length})
                </h2>
                <p className="mt-0.5 text-xs text-slate-500">
                  {summary.dataset_note}
                </p>
              </div>

              <div className="flex items-center gap-1 rounded-lg border border-slate-200 bg-slate-50 p-1">
                {(
                  [
                    { id: "all", label: "All" },
                    { id: "matched", label: "Exact Match" },
                    { id: "mismatched", label: "Mismatches" },
                  ] as const
                ).map((tab) => (
                  <button
                    key={tab.id}
                    type="button"
                    onClick={() => setFilterMode(tab.id)}
                    className={`rounded-md px-2.5 py-1 text-xs font-medium transition-colors focus:outline-none focus:ring-2 focus:ring-blue-600 ${
                      filterMode === tab.id
                        ? "bg-white text-slate-900 shadow-xs"
                        : "text-slate-600 hover:text-slate-900"
                    }`}
                  >
                    {tab.label}
                  </button>
                ))}
              </div>
            </div>

            <div className="overflow-x-auto">
              <table className="w-full min-w-[780px] divide-y divide-slate-200 text-left text-sm">
                <thead className="bg-slate-50 text-xs font-semibold uppercase tracking-wide text-slate-500">
                  <tr>
                    <th scope="col" className="px-4 py-3">
                      Ticket
                    </th>
                    <th scope="col" className="px-4 py-3">
                      Expected
                    </th>
                    <th scope="col" className="px-4 py-3">
                      Predicted
                    </th>
                    <th scope="col" className="px-4 py-3">
                      Status
                    </th>
                    <th scope="col" className="px-4 py-3">
                      Notes
                    </th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-200 bg-white">
                  {filteredResults.map((row) => (
                    <tr key={row.id} className="align-top hover:bg-slate-50/70">
                      <td className="max-w-md px-4 py-3.5">
                        <div className="font-mono text-xs font-semibold text-slate-700">
                          {row.id}
                        </div>
                        <p className="mt-1 text-xs leading-relaxed text-slate-600">
                          {row.ticket_text}
                        </p>
                      </td>
                      <td className="px-4 py-3.5">
                        <div className="flex flex-col items-start gap-1.5">
                          <TopicBadge topic={row.expected_topic} size="sm" />
                          <UrgencyBadge
                            urgency={row.expected_urgency}
                            size="sm"
                          />
                        </div>
                      </td>
                      <td className="px-4 py-3.5">
                        <div className="flex flex-col items-start gap-1.5">
                          <TopicBadge topic={row.predicted_topic} size="sm" />
                          <UrgencyBadge
                            urgency={row.predicted_urgency}
                            size="sm"
                          />
                        </div>
                      </td>
                      <td className="px-4 py-3.5">
                        <div className="flex flex-col gap-1 text-xs">
                          <span
                            className={`inline-flex items-center gap-1 font-medium ${
                              row.topic_correct
                                ? "text-emerald-700"
                                : "text-rose-700"
                            }`}
                          >
                            {row.topic_correct ? (
                              <CheckCircle2 className="h-3.5 w-3.5" />
                            ) : (
                              <XCircle className="h-3.5 w-3.5" />
                            )}
                            Topic
                          </span>
                          <span
                            className={`inline-flex items-center gap-1 font-medium ${
                              row.urgency_correct
                                ? "text-emerald-700"
                                : "text-rose-700"
                            }`}
                          >
                            {row.urgency_correct ? (
                              <CheckCircle2 className="h-3.5 w-3.5" />
                            ) : (
                              <XCircle className="h-3.5 w-3.5" />
                            )}
                            Urgency
                          </span>
                        </div>
                      </td>
                      <td className="max-w-xs px-4 py-3.5 text-xs text-slate-600">
                        <div className="flex flex-wrap gap-1.5">
                          {row.human_review_required && (
                            <span className="inline-flex items-center gap-1 rounded border border-[#FECDCA] bg-[#FEF3F2] px-2 py-0.5 text-[11px] font-medium text-[#B42318]">
                              <ShieldAlert className="h-3 w-3" aria-hidden="true" />
                              Review
                            </span>
                          )}
                          {row.used_fallback && (
                            <span className="inline-flex items-center rounded border border-[#FEDF89] bg-[#FFFAEB] px-2 py-0.5 text-[11px] font-medium text-[#B54708]">
                              Fallback
                            </span>
                          )}
                        </div>
                        <p className="mt-1 leading-relaxed text-slate-600">
                          {row.reason}
                        </p>
                      </td>
                    </tr>
                  ))}
                  {filteredResults.length === 0 && (
                    <tr>
                      <td
                        colSpan={5}
                        className="px-4 py-8 text-center text-sm text-slate-500"
                      >
                        No tickets match the selected filter.
                      </td>
                    </tr>
                  )}
                </tbody>
              </table>
            </div>
          </section>
        </>
      ) : null}
    </div>
  );
}
