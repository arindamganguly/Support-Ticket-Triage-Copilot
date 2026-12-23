"use client";

import Link from "next/link";
import { useParams, useSearchParams } from "next/navigation";
import { Suspense, useEffect, useState } from "react";
import {
  AlertCircle,
  ArrowLeft,
  BookOpen,
  Loader2,
  SearchX,
  Sparkles,
} from "lucide-react";
import { ProtectedRoute } from "@/components/auth/ProtectedRoute";
import { useAuth } from "@/components/auth/AuthProvider";
import { AboutThisAIResultPanel } from "@/components/audit/AboutThisAIResultPanel";
import { TicketActivityTimeline } from "@/components/audit/TicketActivityTimeline";
import { KnowledgeAssistPanel } from "@/components/knowledge-base/KnowledgeAssistPanel";
import { AIOutputReviewSection } from "@/components/feedback/AIOutputReviewSection";
import { TicketCustomerFeedbackCard } from "@/components/feedback/TicketCustomerFeedbackCard";
import { ReplyEditor } from "@/components/reply-editor";
import { SlaOverview } from "@/components/sla/SlaOverview";
import { TicketLanguagePanel } from "@/components/tickets/TicketLanguagePanel";
import { TicketLifecyclePanel } from "@/components/tickets/TicketLifecyclePanel";
import { TriageResultCard } from "@/components/triage-result-card";
import { InlineAlert } from "@/components/ui/feedback";
import {
  ApiError,
  assistTicketWithKnowledge,
  fetchSupportedLanguages,
  fetchTicketAIGenerations,
  fetchTicketById,
} from "@/lib/api";
import {
  AIGenerationItem,
  KnowledgeAssistResponse,
  SupportedLanguageItem,
  TicketDetailResponse,
} from "@/lib/types";

const FALLBACK_LANGUAGES: SupportedLanguageItem[] = [
  { code: "en", name: "English", native_name: "English" },
  { code: "hi", name: "Hindi", native_name: "हिन्दी" },
  { code: "bn", name: "Bengali", native_name: "বাংলা" },
  { code: "es", name: "Spanish", native_name: "Español" },
  { code: "fr", name: "French", native_name: "Français" },
  { code: "de", name: "German", native_name: "Deutsch" },
];

export default function TicketDetailPage() {
  return (
    <ProtectedRoute>
      <Suspense fallback={null}>
        <TicketDetailContent />
      </Suspense>
    </ProtectedRoute>
  );
}

function TicketDetailContent() {
  const params = useParams<{ ticketId: string }>();
  const searchParams = useSearchParams();
  const { user } = useAuth();
  const isFromAdmin = searchParams.get("from") === "admin" && user?.role === "admin";
  const isFromMyTickets = searchParams.get("from") === "my-tickets";
  const backHref = isFromAdmin
    ? "/admin/tickets"
    : isFromMyTickets
      ? "/agent/my-tickets"
      : "/history";
  const backLabel = isFromAdmin
    ? "Back to Ticket Management"
    : isFromMyTickets
      ? "Back to My Tickets"
      : "Back to Ticket History";
  const rawTicketId = params?.ticketId;
  const ticketId = Array.isArray(rawTicketId)
    ? decodeURIComponent(rawTicketId[0])
    : rawTicketId
      ? decodeURIComponent(rawTicketId)
      : "";

  const [ticket, setTicket] = useState<TicketDetailResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [notFound, setNotFound] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [slaRefreshToken, setSlaRefreshToken] = useState(0);
  const [aiOutputsRefreshToken, setAiOutputsRefreshToken] = useState(0);
  const [activityRefreshToken, setActivityRefreshToken] = useState(0);
  const [generations, setGenerations] = useState<AIGenerationItem[]>([]);
  const [generationsLoading, setGenerationsLoading] = useState(false);
  const [inspectedGenerationId, setInspectedGenerationId] = useState<string | null>(
    null
  );
  const [knowledgeAssist, setKnowledgeAssist] =
    useState<KnowledgeAssistResponse | null>(null);
  const [kbLoading, setKbLoading] = useState(false);
  const [kbError, setKbError] = useState<string | null>(null);
  const [draftOverride, setDraftOverride] = useState<string | null>(null);
  const [supportedLanguages, setSupportedLanguages] =
    useState<SupportedLanguageItem[]>(FALLBACK_LANGUAGES);
  const [replyLanguage, setReplyLanguage] = useState<string>("en");
  const [useKnowledgeBase, setUseKnowledgeBase] = useState<boolean>(true);

  useEffect(() => {
    let active = true;
    fetchSupportedLanguages()
      .then((res) => {
        if (active && res.languages.length > 0) {
          setSupportedLanguages(res.languages);
        }
      })
      .catch(() => {
        // Retain static fallback list if languages endpoint fails
      });
    return () => {
      active = false;
    };
  }, []);

  useEffect(() => {
    if (
      ticket?.detected_language_code &&
      supportedLanguages.some((l) => l.code === ticket.detected_language_code)
    ) {
      setReplyLanguage(ticket.detected_language_code);
    } else if (ticket) {
      setReplyLanguage("en");
    }
  }, [ticket?.ticket_id, ticket?.detected_language_code, supportedLanguages, ticket]);

  async function handleGenerateWithSources() {
    if (!ticket || kbLoading) return;
    setKbLoading(true);
    setKbError(null);
    try {
      const assist = await assistTicketWithKnowledge(ticket.ticket_id, {
        replyLanguage,
        useKnowledgeBase,
      });
      setKnowledgeAssist(assist);
      setAiOutputsRefreshToken((t) => t + 1);
      setActivityRefreshToken((t) => t + 1);
      if (assist.answer && (assist.grounded || !useKnowledgeBase)) {
        setDraftOverride(assist.answer);
      }
    } catch (err) {
      setKbError(
        err instanceof Error
          ? err.message
          : "Unable to generate Knowledge Base-assisted reply."
      );
    } finally {
      setKbLoading(false);
    }
  }

  useEffect(() => {
    if (!ticketId) {
      setNotFound(true);
      setLoading(false);
      return;
    }

    let active = true;
    setLoading(true);
    setNotFound(false);
    setError(null);

    fetchTicketById(ticketId)
      .then((data) => {
        if (active) {
          setTicket(data);
        }
      })
      .catch((err) => {
        if (!active) return;
        if (err instanceof ApiError && err.status === 404) {
          setNotFound(true);
        } else {
          setError(
            err instanceof ApiError
              ? err.message
              : "Failed to load saved ticket details."
          );
        }
      })
      .finally(() => {
        if (active) setLoading(false);
      });

    return () => {
      active = false;
    };
  }, [ticketId]);

  useEffect(() => {
    if (!ticketId) return;
    let active = true;
    setGenerationsLoading(true);
    fetchTicketAIGenerations(ticketId, { pageSize: 50 })
      .then((res) => {
        if (active) setGenerations(res.items);
      })
      .catch(() => {
        if (active) setGenerations([]);
      })
      .finally(() => {
        if (active) setGenerationsLoading(false);
      });
    return () => {
      active = false;
    };
  }, [ticketId, aiOutputsRefreshToken]);

  const inspectedGeneration = inspectedGenerationId
    ? generations.find((g) => g.id === inspectedGenerationId) ?? null
    : null;
  const triageGeneration =
    inspectedGeneration?.output_type === "TRIAGE_ANALYSIS"
      ? inspectedGeneration
      : generations.find(
          (g) => g.output_type === "TRIAGE_ANALYSIS" && g.status === "SUCCEEDED"
        ) ??
        generations.find((g) => g.output_type === "TRIAGE_ANALYSIS") ??
        null;
  const replyGeneration =
    inspectedGeneration?.output_type === "REPLY_DRAFT"
      ? inspectedGeneration
      : generations.find(
          (g) => g.output_type === "REPLY_DRAFT" && g.status === "SUCCEEDED"
        ) ??
        generations.find((g) => g.output_type === "REPLY_DRAFT") ??
        null;
  const translationGeneration =
    inspectedGeneration?.output_type === "TRANSLATION"
      ? inspectedGeneration
      : generations.find((g) => g.output_type === "TRANSLATION") ?? null;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <Link
          href={backHref}
          className="inline-flex items-center gap-1.5 rounded-md border border-[#E4E7EC] bg-white px-3 py-1.5 text-xs font-semibold text-[#17212B] hover:bg-[#F2F4F7] focus:outline-none focus:ring-2 focus:ring-[#285779]"
        >
          <ArrowLeft className="h-3.5 w-3.5" aria-hidden="true" />
          <span>{backLabel}</span>
        </Link>

        <Link
          href="/dashboard"
          className="rounded text-xs font-medium text-[#285779] hover:text-[#1F4661] hover:underline focus:outline-none focus:ring-2 focus:ring-[#285779]"
        >
          Analyze another ticket
        </Link>
      </div>

      {loading ? (
        <div className="rounded-lg border border-[#E4E7EC] bg-white p-8 text-center text-sm text-[#667085]">
          <Loader2
            className="mx-auto h-6 w-6 animate-spin text-[#285779]"
            aria-hidden="true"
          />
          <p className="mt-2">Loading saved ticket record...</p>
        </div>
      ) : notFound ? (
        <section className="rounded-lg border border-[#E4E7EC] bg-white p-10 text-center">
          <div className="mx-auto flex h-10 w-10 items-center justify-center rounded-md border border-[#E4E7EC] bg-[#F7F8FA] text-[#667085]">
            <SearchX className="h-5 w-5" aria-hidden="true" />
          </div>
          <h1 className="mt-4 text-base font-semibold text-[#17212B]">
            Saved ticket not found
          </h1>
          <p className="mx-auto mt-1.5 max-w-md text-sm text-[#667085]">
            No saved record matched ID{" "}
            <span className="font-mono text-xs font-semibold text-[#17212B]">{ticketId}</span>
            . It may not exist in the current database.
          </p>
          <div className="mt-5">
            <Link
              href="/history"
              className="inline-flex items-center gap-1.5 rounded-md bg-[#285779] px-4 py-2 text-xs font-semibold text-white hover:bg-[#1F4661] focus:outline-none focus:ring-2 focus:ring-[#285779]"
            >
              Return to Ticket History
            </Link>
          </div>
        </section>
      ) : error ? (
        <div
          role="alert"
          className="flex items-start gap-2.5 rounded-xl border border-rose-200 bg-rose-50 p-4 text-sm text-rose-900"
        >
          <AlertCircle
            className="mt-0.5 h-4 w-4 shrink-0 text-rose-700"
            aria-hidden="true"
          />
          <div>
            <p className="font-semibold">Unable to load ticket</p>
            <p className="mt-0.5 text-xs text-rose-800">{error}</p>
          </div>
        </div>
      ) : ticket ? (
        <div className="grid grid-cols-1 gap-6 lg:grid-cols-12 lg:items-start">
          <div className="space-y-6 lg:col-span-5">
            <TicketLanguagePanel
              ticketId={ticket.ticket_id}
              originalText={ticket.ticket_text}
              detectedCode={ticket.detected_language_code}
              detectedName={ticket.detected_language_name}
              languages={supportedLanguages}
              onDetected={(res) => {
                setTicket((prev) =>
                  prev
                    ? {
                        ...prev,
                        detected_language_code: res.language_code,
                        detected_language_name: res.language_name,
                        language_detected_at: res.detected_at,
                        language_uncertain: res.uncertain,
                      }
                    : prev
                );
                if (
                  res.supported &&
                  res.language_code &&
                  supportedLanguages.some((l) => l.code === res.language_code)
                ) {
                  setReplyLanguage(res.language_code);
                }
              }}
            />

            <TicketLifecyclePanel
              ticketId={ticket.ticket_id}
              onStatusUpdated={(updated) => {
                setTicket((prev) =>
                  prev
                    ? {
                        ...prev,
                        status: updated.status,
                        updated_at: updated.updated_at,
                        allowed_next_statuses: updated.allowed_next_statuses,
                      }
                    : prev
                );
                setSlaRefreshToken((token) => token + 1);
                setActivityRefreshToken((token) => token + 1);
              }}
            />

            <SlaOverview
              ticketId={ticket.ticket_id}
              refreshToken={slaRefreshToken}
            />

            <TicketCustomerFeedbackCard
              ticketId={ticket.ticket_id}
              ticketStatus={ticket.status}
            />

            <TicketActivityTimeline
              ticketId={ticket.ticket_id}
              refreshToken={activityRefreshToken}
              onSelectGeneration={(genId) => {
                setInspectedGenerationId(genId);
                const el = document.getElementById("ai-explainability-section");
                el?.scrollIntoView({ behavior: "smooth", block: "nearest" });
              }}
            />
          </div>

          <div className="space-y-6 lg:col-span-7">
            <div id="ai-explainability-section" className="space-y-3">
              <TriageResultCard result={ticket} showHistoryLink={false} />
              <AboutThisAIResultPanel
                title="About this AI triage result"
                generation={triageGeneration}
                loading={generationsLoading}
                highlighted={
                  Boolean(inspectedGenerationId) &&
                  triageGeneration?.id === inspectedGenerationId
                }
              />
              {translationGeneration && (
                <AboutThisAIResultPanel
                  title="About latest AI translation"
                  generation={translationGeneration}
                  loading={generationsLoading}
                  highlighted={
                    Boolean(inspectedGenerationId) &&
                    translationGeneration.id === inspectedGenerationId
                  }
                />
              )}
            </div>

            <section className="rounded-lg border border-[#E4E7EC] bg-white p-4">
              <div className="flex flex-wrap items-center justify-between gap-3">
                <div className="flex items-start gap-2.5">
                  <BookOpen
                    className="mt-0.5 h-4 w-4 shrink-0 text-[#285779]"
                    aria-hidden="true"
                  />
                  <div>
                    <h3 className="text-sm font-semibold text-[#17212B]">
                      Multilingual Reply &amp; Knowledge Assistance
                    </h3>
                    <p className="text-xs text-[#667085]">
                      Draft a customer-ready reply in the selected language, grounded in published Knowledge Base sources.
                    </p>
                  </div>
                </div>
                <button
                  type="button"
                  disabled={kbLoading}
                  onClick={() => void handleGenerateWithSources()}
                  className="inline-flex items-center gap-1.5 rounded-md bg-[#285779] px-3.5 py-2 text-xs font-semibold text-white hover:bg-[#1F4661] focus:outline-none focus:ring-2 focus:ring-[#285779] disabled:opacity-60"
                >
                  {kbLoading ? (
                    <Loader2 className="h-3.5 w-3.5 animate-spin" aria-hidden="true" />
                  ) : (
                    <Sparkles className="h-3.5 w-3.5" aria-hidden="true" />
                  )}
                  <span>
                    {kbLoading
                      ? "Generating Draft..."
                      : useKnowledgeBase
                        ? "Generate with Sources"
                        : "Generate Reply"}
                  </span>
                </button>
              </div>

              <div className="mt-3 flex flex-wrap items-center justify-between gap-3 border-t border-[#E4E7EC] pt-3">
                <div className="flex items-center gap-2">
                  <label
                    htmlFor="ticket-reply-language"
                    className="text-xs font-medium text-[#17212B]"
                  >
                    Reply language
                  </label>
                  <select
                    id="ticket-reply-language"
                    value={replyLanguage}
                    onChange={(e) => setReplyLanguage(e.target.value)}
                    className="rounded-md border border-[#D0D5DD] bg-white px-2.5 py-1 text-xs text-[#17212B] focus:border-[#285779] focus:outline-none focus:ring-2 focus:ring-[#285779]/20"
                  >
                    {supportedLanguages.map((lang) => (
                      <option key={lang.code} value={lang.code}>
                        {lang.name} ({lang.code})
                      </option>
                    ))}
                  </select>
                </div>

                <label className="flex cursor-pointer items-center gap-2 text-xs text-[#475467]">
                  <input
                    type="checkbox"
                    checked={useKnowledgeBase}
                    onChange={(e) => setUseKnowledgeBase(e.target.checked)}
                    className="h-3.5 w-3.5 rounded border-[#D0D5DD] text-[#285779] focus:ring-[#285779]"
                  />
                  <span>Ground reply with Knowledge Base</span>
                </label>
              </div>

              {kbError && (
                <div className="mt-3">
                  <InlineAlert
                    variant="error"
                    title="Reply generation failed"
                    message={kbError}
                  />
                </div>
              )}
            </section>

            {knowledgeAssist && (
              <KnowledgeAssistPanel
                assist={knowledgeAssist}
                onApplyDraft={(draft) => setDraftOverride(draft)}
              />
            )}

            <ReplyEditor initialDraft={draftOverride ?? ticket.draft_reply} />

            <AboutThisAIResultPanel
              title="About this AI reply draft"
              generation={replyGeneration}
              loading={generationsLoading}
              defaultOpen={Boolean(knowledgeAssist)}
              highlighted={
                Boolean(inspectedGenerationId) &&
                replyGeneration?.id === inspectedGenerationId
              }
            />

            <AIOutputReviewSection
              ticketId={ticket.ticket_id}
              refreshToken={aiOutputsRefreshToken}
            />
          </div>
        </div>
      ) : null}
    </div>
  );
}
