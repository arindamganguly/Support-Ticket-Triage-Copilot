"use client";

import { FormEvent, useEffect, useState } from "react";
import { AlertCircle, CheckCircle2, Loader2, Star } from "lucide-react";
import { BrandMark } from "@/components/ui/brand-mark";
import { InlineAlert } from "@/components/ui/feedback";
import { fetchPublicFeedbackState, submitPublicFeedback } from "@/lib/api";
import { PublicFeedbackFormStateResponse } from "@/lib/types";

interface PublicFeedbackFormProps {
  token: string;
}

const DEFAULT_RATING_LABELS: Record<number, string> = {
  1: "Very poor",
  2: "Poor",
  3: "Fair",
  4: "Good",
  5: "Excellent",
};

export function PublicFeedbackForm({ token }: PublicFeedbackFormProps) {
  const [formState, setFormState] =
    useState<PublicFeedbackFormStateResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState<string | null>(null);

  const [rating, setRating] = useState<number | null>(null);
  const [hoverRating, setHoverRating] = useState<number | null>(null);
  const [comment, setComment] = useState("");
  const [validationError, setValidationError] = useState<string | null>(null);
  const [submitError, setSubmitError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const [submittedAt, setSubmittedAt] = useState<string | null>(null);

  useEffect(() => {
    if (!token) {
      setFormState({
        valid: false,
        status_message:
          "This feedback link is invalid, expired, revoked, or has already been used.",
        max_comment_length: 1000,
        rating_labels: {
          "1": "Very poor",
          "2": "Poor",
          "3": "Fair",
          "4": "Good",
          "5": "Excellent",
        },
      });
      setLoading(false);
      return;
    }

    let active = true;
    setLoading(true);
    setLoadError(null);
    fetchPublicFeedbackState(token)
      .then((res) => {
        if (active) setFormState(res);
      })
      .catch((err) => {
        if (active) {
          setLoadError(
            err instanceof Error
              ? err.message
              : "Unable to verify this feedback link right now."
          );
        }
      })
      .finally(() => {
        if (active) setLoading(false);
      });

    return () => {
      active = false;
    };
  }, [token]);

  const maxCommentLength = formState?.max_comment_length ?? 1000;

  function labelFor(score: number): string {
    return (
      formState?.rating_labels?.[String(score)] ||
      DEFAULT_RATING_LABELS[score] ||
      String(score)
    );
  }

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    if (submitting) return;
    setValidationError(null);
    setSubmitError(null);

    if (rating === null || rating < 1 || rating > 5) {
      setValidationError("Please select a rating between 1 and 5 stars.");
      return;
    }
    if (comment.length > maxCommentLength) {
      setValidationError(
        `Comment cannot exceed ${maxCommentLength} characters.`
      );
      return;
    }

    setSubmitting(true);
    try {
      const res = await submitPublicFeedback(token, {
        rating,
        comment: comment.trim() || undefined,
      });
      setSubmittedAt(res.submitted_at);
    } catch (err) {
      setSubmitError(
        err instanceof Error
          ? err.message
          : "Unable to submit your feedback right now. Please try again."
      );
    } finally {
      setSubmitting(false);
    }
  }

  const displayedStar = hoverRating ?? rating ?? 0;

  return (
    <main className="flex min-h-screen flex-col items-center justify-center bg-[#F7F8FA] px-4 py-10">
      <div className="w-full max-w-lg rounded-lg border border-[#E4E7EC] bg-white p-6 shadow-sm sm:p-8">
        <div className="flex items-center gap-2.5 border-b border-[#E4E7EC] pb-4">
          <BrandMark className="h-8 w-8 shrink-0" />
          <div>
            <p className="text-sm font-semibold text-[#17212B]">
              Support Ticket Triage Copilot
            </p>
            <p className="text-xs text-[#667085]">
              Customer Support Experience Feedback
            </p>
          </div>
        </div>

        {loading ? (
          <div className="flex flex-col items-center justify-center py-12 text-center">
            <Loader2
              className="h-6 w-6 animate-spin text-[#285779]"
              aria-hidden="true"
            />
            <p className="mt-3 text-sm text-[#475467]">
              Validating feedback link...
            </p>
          </div>
        ) : loadError ? (
          <div className="mt-6 space-y-4">
            <InlineAlert
              variant="error"
              title="Service unavailable"
              message={loadError}
            />
          </div>
        ) : submittedAt ? (
          <div className="mt-6 space-y-4 text-center">
            <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-full border border-[#ABEFC6] bg-[#ECFDF3] text-[#067647]">
              <CheckCircle2 className="h-6 w-6" aria-hidden="true" />
            </div>
            <h1 className="text-lg font-semibold text-[#17212B]">
              Thank you for your feedback
            </h1>
            <p className="text-sm text-[#475467]">
              Your support rating has been recorded. You may now close this page.
            </p>
          </div>
        ) : !formState?.valid ? (
          <div className="mt-6 space-y-3 text-center">
            <div className="mx-auto flex h-11 w-11 items-center justify-center rounded-full border border-[#F5D0A9] bg-[#FEF6EE] text-[#B54708]">
              <AlertCircle className="h-5 w-5" aria-hidden="true" />
            </div>
            <h1 className="text-base font-semibold text-[#17212B]">
              Feedback link unavailable
            </h1>
            <p className="text-sm leading-relaxed text-[#475467]">
              {formState?.status_message ||
                "This feedback link is invalid, expired, revoked, or has already been used."}
            </p>
          </div>
        ) : (
          <form onSubmit={handleSubmit} className="mt-6 space-y-5" noValidate>
            <div>
              <h1 className="text-lg font-semibold text-[#17212B]">
                Rate your support experience
              </h1>
              <p className="mt-1 text-xs leading-relaxed text-[#667085]">
                Your anonymous rating helps our support team improve service quality. Do not include passwords or sensitive personal details.
              </p>
            </div>

            {validationError && (
              <InlineAlert
                variant="error"
                title="Check your rating"
                message={validationError}
              />
            )}

            {submitError && (
              <InlineAlert
                variant="error"
                title="Submission failed"
                message={submitError}
              />
            )}

            <fieldset className="space-y-2">
              <legend className="text-xs font-medium text-[#17212B]">
                Overall satisfaction <span className="text-[#B42318]">*</span>
              </legend>

              <div
                className="flex flex-wrap items-center gap-2 pt-1"
                role="radiogroup"
                aria-label="Overall satisfaction rating"
              >
                {[1, 2, 3, 4, 5].map((score) => {
                  const selected = rating === score;
                  const lit = displayedStar >= score;
                  return (
                    <label
                      key={score}
                      onMouseEnter={() => setHoverRating(score)}
                      onMouseLeave={() => setHoverRating(null)}
                      className={`flex cursor-pointer flex-col items-center rounded-md border px-3 py-2 text-center transition-colors focus-within:ring-2 focus-within:ring-[#285779] ${
                        selected
                          ? "border-[#285779] bg-[#EEF4F8] text-[#1F4661]"
                          : "border-[#E4E7EC] bg-white text-[#475467] hover:border-[#C5D7E5]"
                      }`}
                    >
                      <input
                        type="radio"
                        name="rating"
                        value={score}
                        checked={selected}
                        onChange={() => {
                          setRating(score);
                          setValidationError(null);
                        }}
                        aria-label={`${score} out of 5: ${labelFor(score)}`}
                        className="sr-only"
                      />
                      <Star
                        className={`h-5 w-5 ${
                          lit
                            ? "fill-[#F79009] text-[#F79009]"
                            : "text-[#D0D5DD]"
                        }`}
                        aria-hidden="true"
                      />
                      <span className="mt-1 text-[11px] font-medium">
                        {labelFor(score)}
                      </span>
                    </label>
                  );
                })}
              </div>
            </fieldset>

            <div>
              <div className="flex items-center justify-between">
                <label
                  htmlFor="public-feedback-comment"
                  className="block text-xs font-medium text-[#17212B]"
                >
                  Additional comments (optional)
                </label>
                <span className="text-[11px] text-[#667085] tabular-nums">
                  {comment.length} / {maxCommentLength}
                </span>
              </div>
              <textarea
                id="public-feedback-comment"
                rows={4}
                maxLength={maxCommentLength}
                value={comment}
                onChange={(e) => setComment(e.target.value)}
                disabled={submitting}
                placeholder="Share what went well or what could have been clearer..."
                className="mt-1.5 w-full rounded-md border border-[#D0D5DD] px-3 py-2 text-sm text-[#17212B] focus:border-[#285779] focus:outline-none focus:ring-2 focus:ring-[#285779]/20"
              />
            </div>

            <button
              type="submit"
              disabled={submitting}
              className="inline-flex w-full items-center justify-center gap-2 rounded-md bg-[#285779] px-4 py-2.5 text-sm font-semibold text-white hover:bg-[#1F4661] focus:outline-none focus:ring-2 focus:ring-[#285779] disabled:opacity-60"
            >
              {submitting && (
                <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
              )}
              <span>{submitting ? "Submitting..." : "Submit Feedback"}</span>
            </button>
          </form>
        )}
      </div>
    </main>
  );
}
