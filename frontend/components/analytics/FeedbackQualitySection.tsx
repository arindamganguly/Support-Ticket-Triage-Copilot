"use client";

import { useCallback, useEffect, useState } from "react";
import { Info, Loader2, MessageSquareHeart, ShieldCheck, Star } from "lucide-react";
import { InlineAlert } from "@/components/ui/feedback";
import {
  fetchAdminFeedbackQualityAnalytics,
  fetchAgentFeedbackQualityAnalytics,
} from "@/lib/api";
import {
  AnalyticsFilterState,
  FeedbackQualityAnalyticsResponse,
  ReviewType,
} from "@/lib/types";

interface FeedbackQualitySectionProps {
  mode: "admin" | "agent";
  filters: AnalyticsFilterState;
  dateValidationError: string | null;
}

export function FeedbackQualitySection({
  mode,
  filters,
  dateValidationError,
}: FeedbackQualitySectionProps) {
  const [language, setLanguage] = useState("");
  const [provider, setProvider] = useState("");
  const [reviewType, setReviewType] = useState<ReviewType | "">("");

  const [data, setData] = useState<FeedbackQualityAnalyticsResponse | null>(
    null
  );
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadData = useCallback(async () => {
    if (dateValidationError) return;
    setLoading(true);
    setError(null);
    try {
      const extra = {
        language: language || undefined,
        provider: provider || undefined,
        reviewType: reviewType || undefined,
      };
      const res =
        mode === "admin"
          ? await fetchAdminFeedbackQualityAnalytics(filters, extra)
          : await fetchAgentFeedbackQualityAnalytics(filters, extra);
      setData(res);
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "Unable to load customer feedback and AI quality metrics."
      );
    } finally {
      setLoading(false);
    }
  }, [mode, filters, dateValidationError, language, provider, reviewType]);

  useEffect(() => {
    void loadData();
  }, [loadData]);

  const csat = data?.customer_satisfaction;
  const ai = data?.ai_quality;

  return (
    <section
      aria-labelledby="feedback-quality-analytics-heading"
      className="space-y-4 rounded-lg border border-[#E4E7EC] bg-white p-5"
    >
      <div className="flex flex-wrap items-start justify-between gap-3 border-b border-[#E4E7EC] pb-4">
        <div>
          <h2
            id="feedback-quality-analytics-heading"
            className="text-base font-semibold text-[#17212B]"
          >
            {mode === "admin"
              ? "Customer Satisfaction vs. Internal AI Quality"
              : "My Customer Feedback & AI Output Reviews"}
          </h2>
          <p className="mt-0.5 text-xs text-[#667085]">
            Customer ratings and internal AI evaluations are tracked separately with explicit sample sizes.
          </p>
        </div>

        {/* Focused Day 11 filters (language, provider/model source, review type) */}
        <div className="flex flex-wrap items-center gap-2">
          <select
            aria-label="Filter by language"
            value={language}
            onChange={(e) => setLanguage(e.target.value)}
            className="rounded-md border border-[#D0D5DD] bg-white px-2.5 py-1.5 text-xs text-[#17212B]"
          >
            <option value="">All languages</option>
            <option value="en">English (en)</option>
            <option value="hi">Hindi (hi)</option>
            <option value="bn">Bengali (bn)</option>
            <option value="es">Spanish (es)</option>
            <option value="fr">French (fr)</option>
            <option value="de">German (de)</option>
          </select>

          <select
            aria-label="Filter by AI provider"
            value={provider}
            onChange={(e) => setProvider(e.target.value)}
            className="rounded-md border border-[#D0D5DD] bg-white px-2.5 py-1.5 text-xs text-[#17212B]"
          >
            <option value="">All AI providers</option>
            <option value="gemini">gemini</option>
            <option value="deterministic_fallback">deterministic_fallback</option>
          </select>

          <select
            aria-label="Filter by AI review type"
            value={reviewType}
            onChange={(e) => setReviewType(e.target.value as ReviewType | "")}
            className="rounded-md border border-[#D0D5DD] bg-white px-2.5 py-1.5 text-xs text-[#17212B]"
          >
            <option value="">All review types</option>
            <option value="AGENT_USAGE">Agent Usage</option>
            <option value="TRIAGE_REVIEW">Triage Accuracy</option>
            <option value="HUMAN_QUALITY_REVIEW">Human Rubric</option>
          </select>
        </div>
      </div>

      {error && (
        <InlineAlert
          variant="error"
          title="Analytics load failed"
          message={error}
        />
      )}

      {loading && !data ? (
        <div className="flex items-center gap-2 py-6 text-xs text-[#667085]">
          <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
          <span>Loading satisfaction and quality metrics...</span>
        </div>
      ) : data && csat && ai ? (
        <div className="space-y-6">
          <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
            {/* LEFT: Customer Satisfaction (Strictly Separate) */}
            <div className="space-y-4 rounded-lg border border-[#E4E7EC] bg-[#F7F8FA]/60 p-4">
              <div className="flex items-center justify-between">
                <h3 className="flex items-center gap-1.5 text-sm font-semibold text-[#17212B]">
                  <MessageSquareHeart
                    className="h-4 w-4 text-[#285779]"
                    aria-hidden="true"
                  />
                  <span>Customer Satisfaction (Support Experience)</span>
                </h3>
                <span className="text-xs font-medium text-[#667085] tabular-nums">
                  n={csat.submission_count}
                </span>
              </div>

              {csat.submission_count === 0 && csat.eligible_opportunity_count === 0 ? (
                <p className="rounded-md border border-dashed border-[#D0D5DD] bg-white p-4 text-xs text-[#667085]">
                  No customer feedback has been submitted in this period.
                </p>
              ) : (
                <>
                  <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
                    <div className="rounded-md border border-[#E4E7EC] bg-white p-3">
                      <p className="text-[11px] font-medium text-[#667085]">
                        Submissions
                      </p>
                      <p className="mt-1 text-lg font-semibold text-[#17212B] tabular-nums">
                        {csat.submission_count}
                      </p>
                    </div>
                    <div className="rounded-md border border-[#E4E7EC] bg-white p-3">
                      <p className="text-[11px] font-medium text-[#667085]">
                        Avg Rating
                      </p>
                      <p className="mt-1 flex items-center gap-1 text-lg font-semibold text-[#17212B] tabular-nums">
                        {csat.average_rating !== null ? (
                          <>
                            <Star className="h-4 w-4 fill-[#F79009] text-[#F79009]" />
                            <span>{csat.average_rating.toFixed(2)}/5</span>
                          </>
                        ) : (
                          "—"
                        )}
                      </p>
                      <p className="text-[10px] text-[#667085] tabular-nums">
                        Denominator: {csat.submission_count}
                      </p>
                    </div>
                    <div className="rounded-md border border-[#E4E7EC] bg-white p-3">
                      <p className="text-[11px] font-medium text-[#667085]">
                        Response Rate
                      </p>
                      <p className="mt-1 text-lg font-semibold text-[#17212B] tabular-nums">
                        {csat.response_rate !== null
                          ? `${csat.response_rate.toFixed(1)}%`
                          : "—"}
                      </p>
                      <p className="text-[10px] text-[#667085] tabular-nums">
                        {csat.responded_opportunity_count} /{" "}
                        {csat.eligible_opportunity_count} eligible links
                      </p>
                    </div>
                  </div>

                  {csat.submission_count === 0 ? (
                    <p className="rounded border border-dashed border-[#D0D5DD] bg-white p-3 text-xs text-[#667085]">
                      No customer feedback has been submitted in this period yet.
                    </p>
                  ) : (
                    <div className="space-y-1.5 rounded-md border border-[#E4E7EC] bg-white p-3">
                      <p className="text-[11px] font-semibold uppercase tracking-wide text-[#667085]">
                        Rating Distribution (n={csat.submission_count})
                      </p>
                      {csat.rating_distribution.map((bucket) => (
                        <div
                          key={bucket.rating}
                          className="flex items-center gap-2 text-xs"
                        >
                          <span className="w-20 shrink-0 text-[#475467]">
                            {bucket.rating}★ {bucket.label}
                          </span>
                          <div className="h-2 flex-1 overflow-hidden rounded-full bg-[#F2F4F7]">
                            <div
                              className="h-full rounded-full bg-[#285779]"
                              style={{ width: `${bucket.percentage}%` }}
                            />
                          </div>
                          <span className="w-20 text-right font-medium text-[#17212B] tabular-nums">
                            {bucket.count} ({bucket.percentage.toFixed(0)}%)
                          </span>
                        </div>
                      ))}
                    </div>
                  )}
                </>
              )}
            </div>

            {/* RIGHT: Internal AI Quality (Strictly Separate) */}
            <div className="space-y-4 rounded-lg border border-[#E4E7EC] bg-[#F7F8FA]/60 p-4">
              <div className="flex items-center justify-between">
                <h3 className="flex items-center gap-1.5 text-sm font-semibold text-[#17212B]">
                  <ShieldCheck
                    className="h-4 w-4 text-[#285779]"
                    aria-hidden="true"
                  />
                  <span>Internal AI Response &amp; Triage Quality</span>
                </h3>
                <span className="text-xs font-medium text-[#667085] tabular-nums">
                  {ai.total_usage_reviews +
                    ai.total_triage_reviews +
                    ai.total_quality_reviews}{" "}
                  reviews
                </span>
              </div>

              {ai.total_usage_reviews === 0 &&
              ai.total_triage_reviews === 0 &&
              ai.total_quality_reviews === 0 ? (
                <p className="rounded-md border border-dashed border-[#D0D5DD] bg-white p-4 text-xs text-[#667085]">
                  No internal AI output reviews have been recorded in this period.
                </p>
              ) : (
                <div className="space-y-3">
                  {/* Usage Outcomes */}
                  <div className="rounded-md border border-[#E4E7EC] bg-white p-3">
                    <div className="flex items-center justify-between text-xs">
                      <span className="font-semibold text-[#17212B]">
                        AI Reply Draft Usage (n={ai.total_usage_reviews})
                      </span>
                      <span className="text-[#667085] tabular-nums">
                        Usefulness:{" "}
                        {ai.average_usefulness_rating !== null
                          ? `${ai.average_usefulness_rating.toFixed(2)}/5 (n=${ai.usefulness_rating_count})`
                          : "—"}
                      </span>
                    </div>
                    <div className="mt-2 grid grid-cols-3 gap-2 text-center text-xs">
                      <div className="rounded border border-[#E4E7EC] bg-[#F7F8FA] p-2">
                        <p className="text-[11px] text-[#667085]">Used as-is</p>
                        <p className="mt-0.5 font-semibold text-[#067647] tabular-nums">
                          {ai.used_as_generated_rate !== null
                            ? `${ai.used_as_generated_rate.toFixed(1)}%`
                            : "—"}{" "}
                          ({ai.used_as_generated_count})
                        </p>
                      </div>
                      <div className="rounded border border-[#E4E7EC] bg-[#F7F8FA] p-2">
                        <p className="text-[11px] text-[#667085]">Edited</p>
                        <p className="mt-0.5 font-semibold text-[#285779] tabular-nums">
                          {ai.edited_rate !== null
                            ? `${ai.edited_rate.toFixed(1)}%`
                            : "—"}{" "}
                          ({ai.edited_count})
                        </p>
                      </div>
                      <div className="rounded border border-[#E4E7EC] bg-[#F7F8FA] p-2">
                        <p className="text-[11px] text-[#667085]">Rejected</p>
                        <p className="mt-0.5 font-semibold text-[#B42318] tabular-nums">
                          {ai.rejected_rate !== null
                            ? `${ai.rejected_rate.toFixed(1)}%`
                            : "—"}{" "}
                          ({ai.rejected_count})
                        </p>
                      </div>
                    </div>
                  </div>

                  {/* Triage Correctness (Yes/No denominator separate from Unsure/missing) */}
                  <div className="rounded-md border border-[#E4E7EC] bg-white p-3 text-xs">
                    <p className="font-semibold text-[#17212B]">
                      Triage Correctness (n={ai.total_triage_reviews})
                    </p>
                    <div className="mt-2 grid grid-cols-1 gap-2 sm:grid-cols-2">
                      <div className="rounded border border-[#E4E7EC] bg-[#F7F8FA] p-2">
                        <p className="text-[11px] text-[#667085]">
                          Category Correctness
                        </p>
                        <p className="mt-0.5 font-semibold text-[#17212B] tabular-nums">
                          {ai.category_correctness_rate !== null
                            ? `${ai.category_correctness_rate.toFixed(1)}%`
                            : "—"}{" "}
                          <span className="font-normal text-[#667085]">
                            ({ai.category_yes_count}/{ai.category_decided_count} Yes/No)
                          </span>
                        </p>
                        <p className="text-[10px] text-[#667085] tabular-nums">
                          Unsure: {ai.category_unsure_count} · Unanswered:{" "}
                          {ai.category_missing_count}
                        </p>
                      </div>
                      <div className="rounded border border-[#E4E7EC] bg-[#F7F8FA] p-2">
                        <p className="text-[11px] text-[#667085]">
                          Urgency Correctness
                        </p>
                        <p className="mt-0.5 font-semibold text-[#17212B] tabular-nums">
                          {ai.urgency_correctness_rate !== null
                            ? `${ai.urgency_correctness_rate.toFixed(1)}%`
                            : "—"}{" "}
                          <span className="font-normal text-[#667085]">
                            ({ai.urgency_yes_count}/{ai.urgency_decided_count} Yes/No)
                          </span>
                        </p>
                        <p className="text-[10px] text-[#667085] tabular-nums">
                          Unsure: {ai.urgency_unsure_count} · Unanswered:{" "}
                          {ai.urgency_missing_count}
                        </p>
                      </div>
                    </div>
                  </div>

                  {/* Human Quality Rubric Decisions & Dimension Averages */}
                  <div className="rounded-md border border-[#E4E7EC] bg-white p-3 text-xs">
                    <div className="flex flex-wrap items-center justify-between gap-1">
                      <span className="font-semibold text-[#17212B]">
                        Human Quality Rubric (n={ai.total_quality_reviews})
                      </span>
                      <span className="text-[11px] text-[#475467] tabular-nums">
                        Pass: {ai.pass_count} · Needs Imp: {ai.needs_improvement_count} · Fail: {ai.fail_count}
                      </span>
                    </div>

                    <div className="mt-2 grid grid-cols-1 gap-1.5 sm:grid-cols-2">
                      {ai.rubric_dimensions.map((dim) => (
                        <div
                          key={dim.dimension}
                          className="flex items-center justify-between rounded border border-[#E4E7EC] bg-[#F7F8FA] px-2.5 py-1.5"
                        >
                          <span className="text-[11px] text-[#475467]">
                            {dim.label}
                          </span>
                          <span className="font-semibold text-[#17212B] tabular-nums">
                            {dim.average !== null
                              ? `${dim.average.toFixed(2)}/5`
                              : "—"}{" "}
                            <span className="text-[10px] font-normal text-[#667085]">
                              (n={dim.count})
                            </span>
                          </span>
                        </div>
                      ))}
                    </div>
                  </div>
                </div>
              )}
            </div>
          </div>

          {data.metric_notes.length > 0 && (
            <div className="flex items-start gap-2 rounded-md border border-[#C5D7E5] bg-[#EEF4F8]/60 px-3.5 py-2.5 text-xs text-[#1F4661]">
              <Info className="mt-0.5 h-3.5 w-3.5 shrink-0" aria-hidden="true" />
              <ul className="list-disc space-y-0.5 pl-4">
                {data.metric_notes.map((note) => (
                  <li key={note}>{note}</li>
                ))}
              </ul>
            </div>
          )}
        </div>
      ) : null}
    </section>
  );
}
