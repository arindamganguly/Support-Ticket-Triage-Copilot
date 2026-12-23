"use client";

import Link from "next/link";
import { useState } from "react";
import {
  BookOpen,
  ChevronDown,
  ChevronRight,
  Cpu,
  ExternalLink,
  Info,
  ShieldCheck,
} from "lucide-react";
import { useAuth } from "@/components/auth/AuthProvider";
import { AIGenerationItem } from "@/lib/types";

interface AboutThisAIResultPanelProps {
  generation: AIGenerationItem | null;
  loading?: boolean;
  defaultOpen?: boolean;
  title?: string;
  highlighted?: boolean;
}

function formatDateTime(iso: string | null | undefined): string {
  if (!iso) return "Not available";
  const dt = new Date(iso);
  if (Number.isNaN(dt.getTime())) return iso;
  return dt.toLocaleString(undefined, {
    dateStyle: "medium",
    timeStyle: "short",
  });
}

function formatGroundingStatus(status: string): string {
  switch (status) {
    case "sources_retrieved":
      return "Sources retrieved and cited";
    case "no_sources_retrieved":
      return "RAG enabled — no matching sources retrieved";
    case "retrieval_not_used":
      return "Knowledge Base retrieval not used";
    default:
      return "Not available";
  }
}

export function AboutThisAIResultPanel({
  generation,
  loading = false,
  defaultOpen = false,
  title = "About this AI result",
  highlighted = false,
}: AboutThisAIResultPanelProps) {
  const { user } = useAuth();
  const [open, setOpen] = useState(defaultOpen || highlighted);
  const isAdmin = user?.role === "admin";

  return (
    <section
      aria-label={title}
      className={`rounded-lg border bg-[#F7F8FA] transition-colors ${
        highlighted ? "border-[#285779] ring-1 ring-[#285779]/30" : "border-[#E4E7EC]"
      }`}
    >
      <button
        type="button"
        onClick={() => setOpen((prev) => !prev)}
        aria-expanded={open}
        className="flex w-full items-center justify-between gap-2 px-4 py-2.5 text-left text-xs font-semibold text-[#17212B] hover:bg-[#EEF2F6] focus:outline-none focus:ring-2 focus:ring-[#285779]"
      >
        <span className="flex items-center gap-2">
          <Info className="h-3.5 w-3.5 text-[#285779]" aria-hidden="true" />
          <span>{title}</span>
          {generation && (
            <span className="rounded border border-[#D0D5DD] bg-white px-1.5 py-0.5 font-mono text-[10px] font-medium text-[#475467]">
              {generation.output_version ? `v${generation.output_version}` : generation.output_type}
            </span>
          )}
          {generation?.used_fallback && (
            <span className="rounded border border-amber-200 bg-amber-50 px-1.5 py-0.5 text-[10px] font-medium text-amber-800">
              Fallback
            </span>
          )}
        </span>
        {open ? (
          <ChevronDown className="h-4 w-4 text-[#667085]" aria-hidden="true" />
        ) : (
          <ChevronRight className="h-4 w-4 text-[#667085]" aria-hidden="true" />
        )}
      </button>

      {open && (
        <div className="space-y-3 border-t border-[#E4E7EC] bg-white px-4 py-3 text-xs text-[#475467]">
          {loading ? (
            <p className="text-[#667085]">Loading recorded AI generation metadata...</p>
          ) : !generation ? (
            <p className="text-[#667085]">
              Detailed explanation is not available for this generation.
            </p>
          ) : (
            <>
              <dl className="grid grid-cols-1 gap-2 sm:grid-cols-2">
                <div>
                  <dt className="text-[11px] font-medium text-[#667085]">
                    Generation Record ID
                  </dt>
                  <dd className="font-mono text-[11px] text-[#17212B]">
                    {generation.id}
                  </dd>
                </div>
                <div>
                  <dt className="text-[11px] font-medium text-[#667085]">
                    Provider &amp; Model
                  </dt>
                  <dd className="inline-flex items-center gap-1 text-[#17212B]">
                    <Cpu className="h-3 w-3 text-[#667085]" aria-hidden="true" />
                    <span>
                      {generation.provider}
                      {generation.model_name ? ` (${generation.model_name})` : ""}
                      {generation.model_version ? ` · ${generation.model_version}` : ""}
                    </span>
                  </dd>
                </div>
                <div>
                  <dt className="text-[11px] font-medium text-[#667085]">
                    Generated At &amp; Latency
                  </dt>
                  <dd className="tabular-nums text-[#17212B]">
                    {formatDateTime(generation.started_at)}
                    {generation.duration_ms !== null
                      ? ` · ${generation.duration_ms} ms`
                      : " · Duration not recorded"}
                  </dd>
                </div>
                <div>
                  <dt className="text-[11px] font-medium text-[#667085]">
                    Template &amp; Status
                  </dt>
                  <dd className="text-[#17212B]">
                    {generation.template_version ?? "Not recorded"} · {generation.status}
                    {generation.safe_error_code ? ` (${generation.safe_error_code})` : ""}
                  </dd>
                </div>
                <div>
                  <dt className="text-[11px] font-medium text-[#667085]">
                    Language &amp; Translation
                  </dt>
                  <dd className="text-[#17212B]">
                    Input: {generation.input_language ? generation.input_language.toUpperCase() : "Not available"}
                    {" → "}
                    Output: {generation.output_language ? generation.output_language.toUpperCase() : "Not available"}
                    {generation.translation_applied !== null
                      ? generation.translation_applied
                        ? " (Cross-language / translated)"
                        : " (Original language)"
                      : ""}
                  </dd>
                </div>
                {generation.output_type === "TRIAGE_ANALYSIS" && (
                  <div>
                    <dt className="text-[11px] font-medium text-[#667085]">
                      Predicted Category, Urgency &amp; Confidence
                    </dt>
                    <dd className="text-[#17212B]">
                      {generation.predicted_topic?.replace(/_/g, " ") ?? "Not available"} /{" "}
                      {generation.predicted_urgency ?? "Not available"} ·{" "}
                      {generation.confidence !== null
                        ? `Model score ${Math.round(generation.confidence * 100)}% (not a correctness guarantee)`
                        : "Confidence unavailable"}
                    </dd>
                  </div>
                )}
                {generation.output_type === "REPLY_DRAFT" && (
                  <div>
                    <dt className="text-[11px] font-medium text-[#667085]">
                      Knowledge Base Grounding
                    </dt>
                    <dd className="text-[#17212B]">
                      {formatGroundingStatus(generation.grounding_status)}
                    </dd>
                  </div>
                )}
              </dl>

              <div className="rounded-md border border-[#E4E7EC] bg-[#F7F8FA] p-2.5">
                <p className="text-[11px] font-semibold text-[#17212B]">
                  Recorded Basis &amp; Evidence
                </p>
                <p className="mt-1 text-xs text-[#475467]">
                  {generation.evidence_summary
                    ? generation.evidence_summary
                    : "Detailed explanation is not available for this generation."}
                </p>
              </div>

              {generation.output_type === "REPLY_DRAFT" && (
                <div className="space-y-1.5">
                  <p className="flex items-center gap-1.5 text-[11px] font-semibold text-[#17212B]">
                    <BookOpen className="h-3.5 w-3.5 text-[#285779]" aria-hidden="true" />
                    <span>Retrieved Knowledge Sources ({generation.sources.length})</span>
                  </p>
                  {generation.sources.length === 0 ? (
                    <p className="text-xs text-[#667085]">
                      {generation.rag_enabled === false
                        ? "Knowledge Base retrieval was not enabled for this generation."
                        : "No Knowledge Base sources were recorded for this generation."}
                    </p>
                  ) : (
                    <ul className="space-y-1.5">
                      {generation.sources.map((src) => (
                        <li
                          key={src.id}
                          className="rounded-md border border-[#E4E7EC] bg-white px-3 py-2 text-xs"
                        >
                          <div className="flex flex-wrap items-center justify-between gap-2">
                            <span className="font-medium text-[#17212B]">
                              {src.retrieval_rank ? `#${src.retrieval_rank} ` : ""}
                              {src.source_title_snapshot}
                            </span>
                            <div className="flex flex-wrap items-center gap-1.5 text-[11px]">
                              {src.document_version !== null && (
                                <span className="rounded border border-[#D0D5DD] bg-[#F7F8FA] px-1.5 py-0.5 text-[#475467]">
                                  Doc v{src.document_version}
                                </span>
                              )}
                              {src.retrieval_score !== null && (
                                <span
                                  title={src.score_label}
                                  className="rounded border border-[#C5D7E5] bg-[#EEF4F8] px-1.5 py-0.5 tabular-nums text-[#1F4661]"
                                >
                                  Similarity: {src.retrieval_score.toFixed(3)}
                                </span>
                              )}
                            </div>
                          </div>
                          <div className="mt-1 flex flex-wrap items-center justify-between gap-2 text-[11px] text-[#667085]">
                            <span>
                              {src.page_number !== null
                                ? `Page ${src.page_number}`
                                : src.source_section || "Chunk reference"}
                              {src.content_fingerprint
                                ? ` · SHA256 ${src.content_fingerprint.slice(0, 12)}`
                                : ""}
                            </span>
                            {src.content_available && src.knowledge_document_id ? (
                              <Link
                                href={
                                  isAdmin
                                    ? `/admin/knowledge-base`
                                    : `/knowledge`
                                }
                                className="inline-flex items-center gap-1 font-medium text-[#285779] hover:underline"
                              >
                                <span>View in Knowledge Base</span>
                                <ExternalLink className="h-3 w-3" aria-hidden="true" />
                              </Link>
                            ) : (
                              <span className="text-[#B54708]">
                                Source content unavailable (deleted, archived, or superseded)
                              </span>
                            )}
                          </div>
                          {src.retrieval_score !== null && (
                            <p className="mt-1 text-[10px] text-[#667085]">
                              {src.score_label}
                            </p>
                          )}
                        </li>
                      ))}
                    </ul>
                  )}
                </div>
              )}

              {generation.ai_output_id && (
                <div className="flex flex-wrap items-center justify-between gap-2 border-t border-[#E4E7EC] pt-2 text-[11px]">
                  <span className="inline-flex items-center gap-1.5 text-[#475467]">
                    <ShieldCheck className="h-3.5 w-3.5 text-[#285779]" aria-hidden="true" />
                    <span>
                      Agent action:{" "}
                      <strong className="text-[#17212B]">
                        {generation.review_summary.latest_usage_outcome
                          ? generation.review_summary.latest_usage_outcome.replace(/_/g, " ")
                          : generation.review_summary.latest_category_correct
                            ? `Triage ${generation.review_summary.latest_category_correct}`
                            : "Not reviewed"}
                      </strong>
                      {generation.review_summary.latest_quality_decision &&
                        ` · Quality rubric: ${generation.review_summary.latest_quality_decision}`}
                    </span>
                  </span>
                  <a
                    href="#ai-quality-reviews"
                    className="font-medium text-[#285779] hover:underline"
                  >
                    Go to evaluation
                  </a>
                </div>
              )}
            </>
          )}
        </div>
      )}
    </section>
  );
}
