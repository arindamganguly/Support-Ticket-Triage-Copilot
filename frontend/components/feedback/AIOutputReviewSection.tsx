"use client";

import { FormEvent, useCallback, useEffect, useMemo, useState } from "react";
import {
  CheckCircle2,
  ClipboardCheck,
  Loader2,
  ShieldCheck,
  Star,
} from "lucide-react";
import { useAuth } from "@/components/auth/AuthProvider";
import { InlineAlert } from "@/components/ui/feedback";
import {
  fetchAIOutputReviews,
  fetchTicketAIOutputs,
  submitAIQualityReview,
  submitAITriageReview,
  submitAIUsageReview,
} from "@/lib/api";
import {
  AIOutputReviewItem,
  AIOutputSnapshotItem,
  CorrectnessAssessment,
  QualityDecision,
  UsageOutcome,
} from "@/lib/types";

interface AIOutputReviewSectionProps {
  ticketId: string;
  refreshToken?: number;
}

const OUTCOME_OPTIONS: Array<{ value: UsageOutcome; label: string }> = [
  { value: "USED_AS_GENERATED", label: "Used as generated" },
  { value: "EDITED", label: "Edited before use" },
  { value: "REJECTED", label: "Rejected / not used" },
];

const CORRECTNESS_OPTIONS: Array<{
  value: CorrectnessAssessment;
  label: string;
}> = [
  { value: "YES", label: "Yes" },
  { value: "NO", label: "No" },
  { value: "UNSURE", label: "Unsure" },
];

const DECISION_OPTIONS: Array<{ value: QualityDecision; label: string }> = [
  { value: "PASS", label: "Pass" },
  { value: "NEEDS_IMPROVEMENT", label: "Needs improvement" },
  { value: "FAIL", label: "Fail" },
];

function RatingSelector({
  label,
  value,
  onChange,
  optional = false,
}: {
  label: string;
  value: number | null;
  onChange: (val: number | null) => void;
  optional?: boolean;
}) {
  return (
    <div className="flex flex-wrap items-center justify-between gap-2">
      <span className="text-xs font-medium text-[#17212B]">
        {label}
        {optional && (
          <span className="ml-1 font-normal text-[#667085]">(optional)</span>
        )}
      </span>
      <div className="flex items-center gap-1">
        {[1, 2, 3, 4, 5].map((score) => (
          <button
            key={score}
            type="button"
            onClick={() => onChange(value === score && optional ? null : score)}
            aria-label={`${label}: ${score} of 5`}
            className={`rounded border px-2 py-0.5 text-xs font-medium transition-colors ${
              value !== null && score <= value
                ? "border-[#F79009] bg-[#FFFAEB] text-[#B54708]"
                : "border-[#E4E7EC] bg-white text-[#667085] hover:bg-[#F7F8FA]"
            }`}
          >
            {score}
          </button>
        ))}
      </div>
    </div>
  );
}

export function AIOutputReviewSection({
  ticketId,
  refreshToken = 0,
}: AIOutputReviewSectionProps) {
  const { user } = useAuth();
  const isAdmin = user?.role === "admin";

  const [outputs, setOutputs] = useState<AIOutputSnapshotItem[]>([]);
  const [selectedReplyId, setSelectedReplyId] = useState<string>("");
  const [reviews, setReviews] = useState<AIOutputReviewItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [successMsg, setSuccessMsg] = useState<string | null>(null);

  // Reply usage review state
  const [usageOutcome, setUsageOutcome] = useState<UsageOutcome | "">("");
  const [usefulnessRating, setUsefulnessRating] = useState<number | null>(null);
  const [usageReason, setUsageReason] = useState("");
  const [savingUsage, setSavingUsage] = useState(false);

  // Separate triage correctness review state
  const [categoryCorrect, setCategoryCorrect] =
    useState<CorrectnessAssessment>("YES");
  const [urgencyCorrect, setUrgencyCorrect] =
    useState<CorrectnessAssessment>("YES");
  const [triageReason, setTriageReason] = useState("");
  const [savingTriage, setSavingTriage] = useState(false);

  // Human rubric review state (Admin)
  const [showRubric, setShowRubric] = useState(false);
  const [relevanceRating, setRelevanceRating] = useState<number | null>(4);
  const [factualRating, setFactualRating] = useState<number | null>(4);
  const [groundingRating, setGroundingRating] = useState<number | null>(null);
  const [toneRating, setToneRating] = useState<number | null>(4);
  const [safetyRating, setSafetyRating] = useState<number | null>(5);
  const [overallDecision, setOverallDecision] =
    useState<QualityDecision>("PASS");
  const [reviewerNotes, setReviewerNotes] = useState("");
  const [savingQuality, setSavingQuality] = useState(false);

  const replyOutputs = useMemo(
    () =>
      outputs
        .filter((o) => o.output_type === "REPLY_DRAFT")
        .sort((a, b) => b.version - a.version),
    [outputs]
  );

  const triageOutput = useMemo(
    () => outputs.find((o) => o.output_type === "TRIAGE_ANALYSIS") || null,
    [outputs]
  );

  const activeReplyOutput = useMemo(
    () => replyOutputs.find((o) => o.id === selectedReplyId) || replyOutputs[0] || null,
    [replyOutputs, selectedReplyId]
  );

  const loadOutputsAndReviews = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await fetchTicketAIOutputs(ticketId);
      setOutputs(res.items);
      const replies = res.items
        .filter((o) => o.output_type === "REPLY_DRAFT")
        .sort((a, b) => b.version - a.version);
      const targetReplyId =
        replies.some((r) => r.id === selectedReplyId) && selectedReplyId
          ? selectedReplyId
          : replies[0]?.id || "";
      if (targetReplyId && targetReplyId !== selectedReplyId) {
        setSelectedReplyId(targetReplyId);
      }

      const loadedReviews: AIOutputReviewItem[] = [];
      if (targetReplyId) {
        const revRes = await fetchAIOutputReviews(ticketId, targetReplyId);
        loadedReviews.push(...revRes.items);
      }
      const tri = res.items.find((o) => o.output_type === "TRIAGE_ANALYSIS");
      if (tri) {
        const triRev = await fetchAIOutputReviews(ticketId, tri.id);
        loadedReviews.push(...triRev.items);
      }
      setReviews(loadedReviews);
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "Unable to load AI output evaluation state."
      );
    } finally {
      setLoading(false);
    }
  }, [ticketId, selectedReplyId]);

  useEffect(() => {
    void loadOutputsAndReviews();
  }, [loadOutputsAndReviews, refreshToken]);

  async function handleSaveUsage(e: FormEvent) {
    e.preventDefault();
    if (!activeReplyOutput || !usageOutcome || savingUsage) return;
    setSavingUsage(true);
    setError(null);
    setSuccessMsg(null);
    try {
      await submitAIUsageReview(ticketId, activeReplyOutput.id, {
        usage_outcome: usageOutcome,
        usefulness_rating: usefulnessRating ?? undefined,
        reason: usageReason.trim() || undefined,
      });
      setSuccessMsg(
        `Saved reply draft v${activeReplyOutput.version} usage evaluation.`
      );
      await loadOutputsAndReviews();
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Failed to save usage evaluation."
      );
    } finally {
      setSavingUsage(false);
    }
  }

  async function handleSaveTriage(e: FormEvent) {
    e.preventDefault();
    if (!triageOutput || savingTriage) return;
    setSavingTriage(true);
    setError(null);
    setSuccessMsg(null);
    try {
      await submitAITriageReview(ticketId, triageOutput.id, {
        category_correct: categoryCorrect,
        urgency_correct: urgencyCorrect,
        reason: triageReason.trim() || undefined,
      });
      setSuccessMsg("Saved category & urgency correctness evaluation.");
      await loadOutputsAndReviews();
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Failed to save triage evaluation."
      );
    } finally {
      setSavingTriage(false);
    }
  }

  async function handleSaveQuality(e: FormEvent) {
    e.preventDefault();
    if (!activeReplyOutput || savingQuality) return;
    if (
      !relevanceRating ||
      !factualRating ||
      !toneRating ||
      !safetyRating
    ) {
      setError("Complete all required 1-5 rubric scores.");
      return;
    }
    setSavingQuality(true);
    setError(null);
    setSuccessMsg(null);
    try {
      await submitAIQualityReview(ticketId, activeReplyOutput.id, {
        relevance_rating: relevanceRating,
        factual_correctness_rating: factualRating,
        grounding_rating: groundingRating ?? undefined,
        tone_clarity_rating: toneRating,
        policy_safety_rating: safetyRating,
        overall_decision: overallDecision,
        reviewer_notes: reviewerNotes.trim() || undefined,
      });
      setSuccessMsg(
        `Saved human quality rubric review for reply draft v${activeReplyOutput.version}.`
      );
      await loadOutputsAndReviews();
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "Failed to save human quality review."
      );
    } finally {
      setSavingQuality(false);
    }
  }

  const replyReviews = reviews.filter(
    (r) => r.ai_output_id === activeReplyOutput?.id
  );
  const triageReviews = reviews.filter(
    (r) => r.ai_output_id === triageOutput?.id
  );

  return (
    <section
      id="ai-quality-reviews"
      aria-labelledby="ai-output-review-heading"
      className="scroll-mt-24 rounded-lg border border-[#E4E7EC] bg-white p-5"
    >
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <ClipboardCheck
            className="h-4 w-4 text-[#285779]"
            aria-hidden="true"
          />
          <h2
            id="ai-output-review-heading"
            className="text-base font-semibold text-[#17212B]"
          >
            Internal AI Output Review
          </h2>
        </div>

        {replyOutputs.length > 0 && (
          <div className="flex items-center gap-2">
            <label
              htmlFor="ai-output-version-select"
              className="text-xs text-[#667085]"
            >
              Draft snapshot
            </label>
            <select
              id="ai-output-version-select"
              value={activeReplyOutput?.id || ""}
              onChange={(e) => setSelectedReplyId(e.target.value)}
              className="rounded-md border border-[#D0D5DD] bg-white px-2.5 py-1 text-xs text-[#17212B]"
            >
              {replyOutputs.map((out) => (
                <option key={out.id} value={out.id}>
                  v{out.version} · {out.provider}
                  {out.grounded ? " (KB Grounded)" : ""}
                </option>
              ))}
            </select>
          </div>
        )}
      </div>

      <p className="mt-1 text-xs text-[#667085]">
        Optional internal evaluation of AI draft usefulness and triage accuracy. Recorded against the immutable generated snapshot (never overwritten by agent edits).
      </p>

      {error && (
        <div className="mt-3">
          <InlineAlert variant="error" title="Review error" message={error} />
        </div>
      )}
      {successMsg && (
        <div className="mt-3">
          <InlineAlert variant="success" title="Saved" message={successMsg} />
        </div>
      )}

      {loading && outputs.length === 0 ? (
        <div className="mt-4 flex items-center gap-2 text-xs text-[#667085]">
          <Loader2 className="h-3.5 w-3.5 animate-spin" aria-hidden="true" />
          <span>Loading AI snapshots...</span>
        </div>
      ) : (
        <div className="mt-4 space-y-4">
          {/* 1. Reply Draft Usage Evaluation */}
          {activeReplyOutput && (
            <form
              onSubmit={handleSaveUsage}
              className="space-y-3 rounded-md border border-[#E4E7EC] bg-[#F7F8FA] p-3.5"
            >
              <div className="flex flex-wrap items-center justify-between gap-2">
                <h3 className="text-xs font-semibold uppercase tracking-wide text-[#475467]">
                  Reply Draft v{activeReplyOutput.version} Usage
                </h3>
                <span className="text-[11px] text-[#667085]">
                  {activeReplyOutput.used_fallback
                    ? "Fallback"
                    : activeReplyOutput.model_name || activeReplyOutput.provider}
                </span>
              </div>

              <div className="flex flex-wrap gap-2">
                {OUTCOME_OPTIONS.map((opt) => (
                  <button
                    key={opt.value}
                    type="button"
                    onClick={() => setUsageOutcome(opt.value)}
                    className={`rounded-md border px-2.5 py-1 text-xs font-medium transition-colors ${
                      usageOutcome === opt.value
                        ? "border-[#285779] bg-[#285779] text-white"
                        : "border-[#D0D5DD] bg-white text-[#17212B] hover:bg-[#EEF4F8]"
                    }`}
                  >
                    {opt.label}
                  </button>
                ))}
              </div>

              <RatingSelector
                label="Usefulness rating"
                value={usefulnessRating}
                onChange={setUsefulnessRating}
                optional
              />

              <div className="flex flex-wrap items-center gap-2">
                <input
                  type="text"
                  maxLength={1000}
                  value={usageReason}
                  onChange={(e) => setUsageReason(e.target.value)}
                  placeholder="Optional short reason (e.g., needed tone tweak or customer ID)..."
                  aria-label="Reply draft evaluation reason"
                  className="min-w-0 flex-1 rounded-md border border-[#D0D5DD] bg-white px-2.5 py-1.5 text-xs text-[#17212B]"
                />
                <button
                  type="submit"
                  disabled={!usageOutcome || savingUsage}
                  className="rounded-md bg-[#285779] px-3 py-1.5 text-xs font-semibold text-white hover:bg-[#1F4661] disabled:opacity-50"
                >
                  {savingUsage ? "Saving..." : "Save Draft Review"}
                </button>
              </div>
            </form>
          )}

          {/* 2. Separate Triage Category & Urgency Correctness */}
          {triageOutput && (
            <form
              onSubmit={handleSaveTriage}
              className="space-y-3 rounded-md border border-[#E4E7EC] bg-[#F7F8FA] p-3.5"
            >
              <h3 className="text-xs font-semibold uppercase tracking-wide text-[#475467]">
                Triage Classification Accuracy (Category &amp; Urgency)
              </h3>

              <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                <div>
                  <span className="block text-xs font-medium text-[#17212B]">
                    Category correct ({triageOutput.predicted_topic})?
                  </span>
                  <div className="mt-1.5 flex gap-1.5">
                    {CORRECTNESS_OPTIONS.map((opt) => (
                      <button
                        key={opt.value}
                        type="button"
                        onClick={() => setCategoryCorrect(opt.value)}
                        className={`rounded border px-2.5 py-1 text-xs font-medium ${
                          categoryCorrect === opt.value
                            ? "border-[#285779] bg-[#285779] text-white"
                            : "border-[#D0D5DD] bg-white text-[#17212B]"
                        }`}
                      >
                        {opt.label}
                      </button>
                    ))}
                  </div>
                </div>

                <div>
                  <span className="block text-xs font-medium text-[#17212B]">
                    Urgency correct ({triageOutput.predicted_urgency})?
                  </span>
                  <div className="mt-1.5 flex gap-1.5">
                    {CORRECTNESS_OPTIONS.map((opt) => (
                      <button
                        key={opt.value}
                        type="button"
                        onClick={() => setUrgencyCorrect(opt.value)}
                        className={`rounded border px-2.5 py-1 text-xs font-medium ${
                          urgencyCorrect === opt.value
                            ? "border-[#285779] bg-[#285779] text-white"
                            : "border-[#D0D5DD] bg-white text-[#17212B]"
                        }`}
                      >
                        {opt.label}
                      </button>
                    ))}
                  </div>
                </div>
              </div>

              <div className="flex flex-wrap items-center gap-2">
                <input
                  type="text"
                  maxLength={1000}
                  value={triageReason}
                  onChange={(e) => setTriageReason(e.target.value)}
                  placeholder="Optional reason for triage correctness..."
                  aria-label="Triage correctness reason"
                  className="min-w-0 flex-1 rounded-md border border-[#D0D5DD] bg-white px-2.5 py-1.5 text-xs text-[#17212B]"
                />
                <button
                  type="submit"
                  disabled={savingTriage}
                  className="rounded-md border border-[#285779] bg-white px-3 py-1.5 text-xs font-semibold text-[#285779] hover:bg-[#EEF4F8] disabled:opacity-50"
                >
                  {savingTriage ? "Saving..." : "Save Triage Review"}
                </button>
              </div>
            </form>
          )}

          {/* 3. Admin Human Quality Rubric */}
          {isAdmin && activeReplyOutput && (
            <div className="rounded-md border border-[#E4E7EC] bg-white p-3.5">
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-1.5">
                  <ShieldCheck
                    className="h-4 w-4 text-[#285779]"
                    aria-hidden="true"
                  />
                  <h3 className="text-xs font-semibold uppercase tracking-wide text-[#17212B]">
                    Admin Human Quality Rubric (Draft v{activeReplyOutput.version})
                  </h3>
                </div>
                <button
                  type="button"
                  onClick={() => setShowRubric((prev) => !prev)}
                  className="text-xs font-semibold text-[#285779] hover:underline"
                >
                  {showRubric ? "Hide rubric" : "Score rubric"}
                </button>
              </div>

              {showRubric && (
                <form onSubmit={handleSaveQuality} className="mt-3 space-y-2.5 border-t border-[#E4E7EC] pt-3">
                  <RatingSelector
                    label="1. Relevance to customer issue"
                    value={relevanceRating}
                    onChange={setRelevanceRating}
                  />
                  <RatingSelector
                    label="2. Factual correctness"
                    value={factualRating}
                    onChange={setFactualRating}
                  />
                  <RatingSelector
                    label="3. Knowledge-base grounding"
                    value={groundingRating}
                    onChange={setGroundingRating}
                    optional
                  />
                  <RatingSelector
                    label="4. Tone & language clarity"
                    value={toneRating}
                    onChange={setToneRating}
                  />
                  <RatingSelector
                    label="5. Policy & safety compliance"
                    value={safetyRating}
                    onChange={setSafetyRating}
                  />

                  <div className="flex flex-wrap items-center justify-between gap-2 pt-1">
                    <span className="text-xs font-medium text-[#17212B]">
                      Overall decision
                    </span>
                    <div className="flex flex-wrap gap-1.5">
                      {DECISION_OPTIONS.map((opt) => (
                        <button
                          key={opt.value}
                          type="button"
                          onClick={() => setOverallDecision(opt.value)}
                          className={`rounded border px-2.5 py-1 text-xs font-medium ${
                            overallDecision === opt.value
                              ? "border-[#285779] bg-[#285779] text-white"
                              : "border-[#D0D5DD] bg-white text-[#17212B]"
                          }`}
                        >
                          {opt.label}
                        </button>
                      ))}
                    </div>
                  </div>

                  <textarea
                    rows={2}
                    maxLength={2000}
                    value={reviewerNotes}
                    onChange={(e) => setReviewerNotes(e.target.value)}
                    placeholder="Optional reviewer notes..."
                    className="w-full rounded-md border border-[#D0D5DD] px-2.5 py-1.5 text-xs text-[#17212B]"
                  />

                  <div className="flex justify-end">
                    <button
                      type="submit"
                      disabled={savingQuality}
                      className="rounded-md bg-[#285779] px-3.5 py-1.5 text-xs font-semibold text-white hover:bg-[#1F4661] disabled:opacity-50"
                    >
                      {savingQuality ? "Submitting..." : "Submit Quality Review"}
                    </button>
                  </div>
                </form>
              )}
            </div>
          )}

          {/* Recorded Reviews List */}
          {(replyReviews.length > 0 || triageReviews.length > 0) && (
            <div className="space-y-2 border-t border-[#E4E7EC] pt-3">
              <p className="text-[11px] font-semibold uppercase tracking-wide text-[#667085]">
                Recorded Reviews ({replyReviews.length + triageReviews.length})
              </p>
              <ul className="space-y-2">
                {[...replyReviews, ...triageReviews].map((rev) => (
                  <li
                    key={rev.id}
                    className="rounded border border-[#E4E7EC] bg-[#F9FAFB] px-3 py-2 text-xs"
                  >
                    <div className="flex flex-wrap items-center justify-between gap-1">
                      <span className="font-semibold text-[#17212B]">
                        {rev.reviewer_name} ({rev.review_type.replaceAll("_", " ")})
                      </span>
                      {rev.overall_decision && (
                        <span className="inline-flex items-center gap-1 rounded border border-[#C5D7E5] bg-[#EEF4F8] px-1.5 py-0.5 text-[11px] font-semibold text-[#1F4661]">
                          <CheckCircle2 className="h-3 w-3" aria-hidden="true" />
                          <span>{rev.overall_decision}</span>
                        </span>
                      )}
                      {rev.usage_outcome && (
                        <span className="inline-flex items-center gap-1 rounded border border-[#E4E7EC] bg-white px-1.5 py-0.5 text-[11px] font-medium text-[#475467]">
                          <span>{rev.usage_outcome.replaceAll("_", " ")}</span>
                          {rev.usefulness_rating !== null && (
                            <span className="inline-flex items-center gap-0.5 text-[#B54708]">
                              <Star className="h-2.5 w-2.5 fill-[#F79009] text-[#F79009]" />
                              {rev.usefulness_rating}/5
                            </span>
                          )}
                        </span>
                      )}
                      {rev.category_correct && (
                        <span className="text-[11px] text-[#475467]">
                          Category: {rev.category_correct} · Urgency:{" "}
                          {rev.urgency_correct}
                        </span>
                      )}
                    </div>
                    {(rev.reason || rev.reviewer_notes) && (
                      <p className="mt-1 whitespace-pre-wrap break-words text-[#475467]">
                        {rev.reviewer_notes || rev.reason}
                      </p>
                    )}
                  </li>
                ))}
              </ul>
            </div>
          )}
        </div>
      )}
    </section>
  );
}
