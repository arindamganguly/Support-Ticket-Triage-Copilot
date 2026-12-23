"use client";

import { useCallback, useEffect, useState } from "react";
import {
  Activity,
  AlertTriangle,
  BookOpen,
  Clock,
  Download,
  Info,
  Loader2,
  ShieldCheck,
} from "lucide-react";
import { InlineAlert } from "@/components/ui/feedback";
import {
  downloadAIGovernanceCsv,
  fetchAdminAIGovernanceAnalytics,
} from "@/lib/api";
import {
  AIGenerationOutputType,
  AIGenerationStatus,
  AIGovernanceResponse,
  AnalyticsFilterState,
} from "@/lib/types";

interface AIGovernanceSectionProps {
  filters: AnalyticsFilterState;
  dateValidationError: string | null;
}

function formatPct(value: number | null | undefined): string {
  if (value === null || value === undefined) return "N/A";
  return `${value.toFixed(1)}%`;
}

export function AIGovernanceSection({
  filters,
  dateValidationError,
}: AIGovernanceSectionProps) {
  const [outputType, setOutputType] = useState<AIGenerationOutputType | "">("");
  const [provider, setProvider] = useState("");
  const [language, setLanguage] = useState("");
  const [ragEnabled, setRagEnabled] = useState<"true" | "false" | "">("");
  const [status, setStatus] = useState<AIGenerationStatus | "">("");

  const [data, setData] = useState<AIGovernanceResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [exporting, setExporting] = useState(false);
  const [exportError, setExportError] = useState<string | null>(null);

  const loadGovernance = useCallback(async () => {
    if (dateValidationError) return;
    setLoading(true);
    setError(null);
    try {
      const res = await fetchAdminAIGovernanceAnalytics(filters, {
        outputType: outputType || undefined,
        provider: provider || undefined,
        language: language || undefined,
        ragEnabled: ragEnabled || undefined,
        status: status || undefined,
      });
      setData(res);
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "Unable to load AI governance metrics."
      );
    } finally {
      setLoading(false);
    }
  }, [
    filters,
    dateValidationError,
    outputType,
    provider,
    language,
    ragEnabled,
    status,
  ]);

  useEffect(() => {
    void loadGovernance();
  }, [loadGovernance]);

  const handleExport = async () => {
    setExporting(true);
    setExportError(null);
    try {
      await downloadAIGovernanceCsv(filters, {
        outputType: outputType || undefined,
        provider: provider || undefined,
        language: language || undefined,
        ragEnabled: ragEnabled || undefined,
        status: status || undefined,
      });
    } catch (err) {
      setExportError(
        err instanceof Error
          ? err.message
          : "Unable to export AI governance CSV."
      );
    } finally {
      setExporting(false);
    }
  };

  return (
    <section
      aria-labelledby="ai-governance-heading"
      className="space-y-4 rounded-lg border border-[#E4E7EC] bg-white p-5"
    >
      <div className="flex flex-wrap items-start justify-between gap-3 border-b border-[#E4E7EC] pb-4">
        <div>
          <h2
            id="ai-governance-heading"
            className="flex items-center gap-2 text-base font-semibold text-[#17212B]"
          >
            <ShieldCheck className="h-4 w-4 text-[#285779]" aria-hidden="true" />
            <span>AI Governance &amp; Operational Audit</span>
          </h2>
          <p className="mt-1 text-xs text-[#667085]">
            Operational generation telemetry, provider outcomes, latency, RAG coverage, and internal quality evaluations (strictly separate from customer satisfaction).
          </p>
        </div>

        <button
          type="button"
          onClick={() => void handleExport()}
          disabled={exporting || loading || Boolean(dateValidationError)}
          className="inline-flex items-center gap-1.5 rounded-md border border-[#E4E7EC] bg-white px-3 py-1.5 text-xs font-semibold text-[#17212B] hover:bg-[#F2F4F7] focus:outline-none focus:ring-2 focus:ring-[#285779] disabled:opacity-50"
        >
          <Download className="h-3.5 w-3.5 text-[#285779]" aria-hidden="true" />
          <span>{exporting ? "Exporting..." : "Export Governance CSV"}</span>
        </button>
      </div>

      <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-5">
        <div>
          <label
            htmlFor="gov-output-type"
            className="block text-[11px] font-medium text-[#475467]"
          >
            Output Type
          </label>
          <select
            id="gov-output-type"
            value={outputType}
            onChange={(e) =>
              setOutputType(e.target.value as AIGenerationOutputType | "")
            }
            className="mt-1 w-full rounded-md border border-[#D0D5DD] bg-white px-2.5 py-1.5 text-xs text-[#17212B]"
          >
            <option value="">All types</option>
            <option value="TRIAGE_ANALYSIS">Triage analysis</option>
            <option value="REPLY_DRAFT">Reply draft</option>
            <option value="TRANSLATION">Translation</option>
            <option value="LANGUAGE_DETECTION">Language detection</option>
          </select>
        </div>

        <div>
          <label
            htmlFor="gov-status"
            className="block text-[11px] font-medium text-[#475467]"
          >
            Generation Status
          </label>
          <select
            id="gov-status"
            value={status}
            onChange={(e) => setStatus(e.target.value as AIGenerationStatus | "")}
            className="mt-1 w-full rounded-md border border-[#D0D5DD] bg-white px-2.5 py-1.5 text-xs text-[#17212B]"
          >
            <option value="">All statuses</option>
            <option value="SUCCEEDED">Succeeded</option>
            <option value="FAILED">Failed</option>
            <option value="STARTED">In progress (Started)</option>
            <option value="CANCELLED">Cancelled</option>
          </select>
        </div>

        <div>
          <label
            htmlFor="gov-rag"
            className="block text-[11px] font-medium text-[#475467]"
          >
            Knowledge Base RAG
          </label>
          <select
            id="gov-rag"
            value={ragEnabled}
            onChange={(e) =>
              setRagEnabled(e.target.value as "true" | "false" | "")
            }
            className="mt-1 w-full rounded-md border border-[#D0D5DD] bg-white px-2.5 py-1.5 text-xs text-[#17212B]"
          >
            <option value="">All records</option>
            <option value="true">RAG enabled</option>
            <option value="false">RAG disabled</option>
          </select>
        </div>

        <div>
          <label
            htmlFor="gov-provider"
            className="block text-[11px] font-medium text-[#475467]"
          >
            Provider
          </label>
          <input
            id="gov-provider"
            type="text"
            value={provider}
            onChange={(e) => setProvider(e.target.value)}
            placeholder="e.g. gemini"
            className="mt-1 w-full rounded-md border border-[#D0D5DD] bg-white px-2.5 py-1.5 text-xs text-[#17212B]"
          />
        </div>

        <div>
          <label
            htmlFor="gov-language"
            className="block text-[11px] font-medium text-[#475467]"
          >
            Language Code
          </label>
          <input
            id="gov-language"
            type="text"
            value={language}
            onChange={(e) => setLanguage(e.target.value)}
            placeholder="e.g. en, hi, es"
            className="mt-1 w-full rounded-md border border-[#D0D5DD] bg-white px-2.5 py-1.5 text-xs text-[#17212B]"
          />
        </div>
      </div>

      {(error || exportError) && (
        <InlineAlert
          variant="error"
          title="AI Governance Error"
          message={exportError || error || ""}
        />
      )}

      {loading ? (
        <div className="flex items-center gap-2 py-6 text-xs text-[#667085]">
          <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
          <span>Aggregating AI governance metrics...</span>
        </div>
      ) : data ? (
        <>
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <div className="rounded-lg border border-[#E4E7EC] bg-[#F7F8FA] p-4">
              <div className="flex items-center justify-between">
                <span className="text-xs font-semibold uppercase tracking-wide text-[#667085]">
                  Generation Success Rate
                </span>
                <Activity className="h-4 w-4 text-[#067647]" aria-hidden="true" />
              </div>
              <p className="mt-2 text-2xl font-semibold tabular-nums text-[#17212B]">
                {formatPct(data.success_rate)}
              </p>
              <p className="mt-1 text-xs text-[#667085]">
                {data.succeeded_count} succeeded / {data.completed_attempts} completed (in-progress: {data.in_progress_count}, cancelled: {data.cancelled_count})
              </p>
            </div>

            <div className="rounded-lg border border-[#E4E7EC] bg-[#F7F8FA] p-4">
              <div className="flex items-center justify-between">
                <span className="text-xs font-semibold uppercase tracking-wide text-[#667085]">
                  Generation Failure Rate
                </span>
                <AlertTriangle className="h-4 w-4 text-[#B54708]" aria-hidden="true" />
              </div>
              <p className="mt-2 text-2xl font-semibold tabular-nums text-[#17212B]">
                {formatPct(data.failure_rate)}
              </p>
              <p className="mt-1 text-xs text-[#667085]">
                {data.failed_count} failed / {data.completed_attempts} completed ({data.total_attempts} total attempts)
              </p>
            </div>

            <div className="rounded-lg border border-[#E4E7EC] bg-[#F7F8FA] p-4">
              <div className="flex items-center justify-between">
                <span className="text-xs font-semibold uppercase tracking-wide text-[#667085]">
                  Avg Generation Latency
                </span>
                <Clock className="h-4 w-4 text-[#285779]" aria-hidden="true" />
              </div>
              <p className="mt-2 text-2xl font-semibold tabular-nums text-[#17212B]">
                {data.latency.average_ms !== null
                  ? `${Math.round(data.latency.average_ms)} ms`
                  : "N/A"}
              </p>
              <p className="mt-1 text-xs text-[#667085]">
                {data.latency.sample_count} valid samples
                {data.latency.p50_ms !== null && data.latency.p95_ms !== null
                  ? ` · p50 ${Math.round(data.latency.p50_ms)} ms · p95 ${Math.round(data.latency.p95_ms)} ms`
                  : ""}
              </p>
            </div>

            <div className="rounded-lg border border-[#E4E7EC] bg-[#F7F8FA] p-4">
              <div className="flex items-center justify-between">
                <span className="text-xs font-semibold uppercase tracking-wide text-[#667085]">
                  RAG Usage Share
                </span>
                <BookOpen className="h-4 w-4 text-[#285779]" aria-hidden="true" />
              </div>
              <p className="mt-2 text-2xl font-semibold tabular-nums text-[#17212B]">
                {formatPct(data.rag_usage_share)}
              </p>
              <p className="mt-1 text-xs text-[#667085]">
                {data.rag_enabled_count} RAG-enabled / {data.rag_eligible_count} known-applicability generations
              </p>
            </div>
          </div>

          <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
            <div className="rounded-lg border border-[#E4E7EC] bg-white p-4">
              <h3 className="text-xs font-semibold uppercase tracking-wide text-[#667085]">
                By Output Type
              </h3>
              {data.by_output_type.length === 0 ? (
                <p className="mt-2 text-xs text-[#667085]">No records in period.</p>
              ) : (
                <ul className="mt-2.5 space-y-1.5 text-xs">
                  {data.by_output_type.map((b) => (
                    <li key={b.key} className="flex items-center justify-between">
                      <span className="text-[#17212B]">{b.label}</span>
                      <span className="tabular-nums font-medium text-[#475467]">
                        {b.count} ({b.percentage.toFixed(1)}%)
                      </span>
                    </li>
                  ))}
                </ul>
              )}
            </div>

            <div className="rounded-lg border border-[#E4E7EC] bg-white p-4">
              <h3 className="text-xs font-semibold uppercase tracking-wide text-[#667085]">
                By Model / Provider
              </h3>
              {data.by_provider.length === 0 ? (
                <p className="mt-2 text-xs text-[#667085]">No records in period.</p>
              ) : (
                <ul className="mt-2.5 space-y-1.5 text-xs">
                  {data.by_provider.map((b) => (
                    <li key={b.key} className="flex items-center justify-between">
                      <span className="font-mono text-[11px] text-[#17212B]">
                        {b.label}
                      </span>
                      <span className="tabular-nums font-medium text-[#475467]">
                        {b.count} ({b.percentage.toFixed(1)}%)
                      </span>
                    </li>
                  ))}
                </ul>
              )}
            </div>

            <div className="rounded-lg border border-[#E4E7EC] bg-white p-4">
              <h3 className="text-xs font-semibold uppercase tracking-wide text-[#667085]">
                By Language
              </h3>
              {data.by_language.length === 0 ? (
                <p className="mt-2 text-xs text-[#667085]">No records in period.</p>
              ) : (
                <ul className="mt-2.5 space-y-1.5 text-xs">
                  {data.by_language.map((b) => (
                    <li key={b.key} className="flex items-center justify-between">
                      <span className="text-[#17212B]">{b.label}</span>
                      <span className="tabular-nums font-medium text-[#475467]">
                        {b.count} ({b.percentage.toFixed(1)}%)
                      </span>
                    </li>
                  ))}
                </ul>
              )}
            </div>
          </div>

          <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
            <div className="rounded-lg border border-[#E4E7EC] bg-white p-4">
              <h3 className="text-xs font-semibold uppercase tracking-wide text-[#667085]">
                Daily Generation Activity
              </h3>
              {data.by_date.length === 0 ? (
                <p className="mt-2 text-xs text-[#667085]">
                  No generation attempts recorded in the selected window.
                </p>
              ) : (
                <div className="mt-2 max-h-48 overflow-y-auto">
                  <table className="w-full text-left text-xs">
                    <thead>
                      <tr className="border-b border-[#E4E7EC] text-[11px] text-[#667085]">
                        <th className="py-1.5 font-medium">Date</th>
                        <th className="py-1.5 text-right font-medium">Total</th>
                        <th className="py-1.5 text-right font-medium">Succeeded</th>
                        <th className="py-1.5 text-right font-medium">Failed</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-[#F2F4F7]">
                      {data.by_date.map((d) => (
                        <tr key={d.date}>
                          <td className="py-1.5 font-mono text-[11px] text-[#17212B]">
                            {d.date}
                          </td>
                          <td className="py-1.5 text-right tabular-nums text-[#17212B]">
                            {d.total}
                          </td>
                          <td className="py-1.5 text-right tabular-nums text-[#067647]">
                            {d.succeeded}
                          </td>
                          <td className="py-1.5 text-right tabular-nums text-[#B42318]">
                            {d.failed}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </div>

            <div className="rounded-lg border border-[#E4E7EC] bg-white p-4">
              <h3 className="text-xs font-semibold uppercase tracking-wide text-[#667085]">
                Linked Day 11 Staff Reviews
              </h3>
              <dl className="mt-2.5 grid grid-cols-1 gap-2 text-xs sm:grid-cols-2">
                <div>
                  <dt className="text-[#667085]">Draft Usage Outcomes</dt>
                  <dd className="mt-0.5 font-medium text-[#17212B]">
                    {data.ai_quality.total_usage_reviews === 0
                      ? "No usage reviews recorded"
                      : `${data.ai_quality.used_as_generated_count} used · ${data.ai_quality.edited_count} edited · ${data.ai_quality.rejected_count} rejected (n=${data.ai_quality.total_usage_reviews})`}
                  </dd>
                </div>
                <div>
                  <dt className="text-[#667085]">Triage Review Correctness</dt>
                  <dd className="mt-0.5 font-medium text-[#17212B]">
                    Cat: {formatPct(data.ai_quality.category_correctness_rate)} (n={data.ai_quality.category_decided_count}) · Urg: {formatPct(data.ai_quality.urgency_correctness_rate)} (n={data.ai_quality.urgency_decided_count})
                  </dd>
                </div>
                <div>
                  <dt className="text-[#667085]">Human Rubric Decisions</dt>
                  <dd className="mt-0.5 font-medium text-[#17212B]">
                    {data.ai_quality.total_quality_reviews === 0
                      ? "No quality reviews recorded"
                      : `${data.ai_quality.pass_count} Pass · ${data.ai_quality.needs_improvement_count} Needs improvement · ${data.ai_quality.fail_count} Fail (n=${data.ai_quality.total_quality_reviews})`}
                  </dd>
                </div>
              </dl>
            </div>
          </div>

          {data.metric_notes.length > 0 && (
            <div className="rounded-md border border-[#E4E7EC] bg-[#F7F8FA] p-3 text-[11px] text-[#667085]">
              <p className="flex items-center gap-1.5 font-semibold text-[#17212B]">
                <Info className="h-3.5 w-3.5 text-[#285779]" aria-hidden="true" />
                <span>Governance Metric Definitions</span>
              </p>
              <ul className="mt-1.5 list-disc space-y-0.5 pl-5">
                {data.metric_notes.map((note) => (
                  <li key={note}>{note}</li>
                ))}
              </ul>
            </div>
          )}
        </>
      ) : null}
    </section>
  );
}
