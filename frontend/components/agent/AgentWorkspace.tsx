"use client";

import Link from "next/link";
import { useCallback, useEffect, useMemo, useState } from "react";
import {
  AlertCircle,
  ArrowRight,
  BookOpen,
  Eye,
  Inbox,
  Search,
  Ticket,
} from "lucide-react";
import { KnowledgeAssistPanel } from "@/components/knowledge-base/KnowledgeAssistPanel";
import { ReplyEditor } from "@/components/reply-editor";
import { SampleTicketPicker } from "@/components/sample-ticket-picker";
import { TicketInput } from "@/components/ticket-input";
import { TriageResultCard } from "@/components/triage-result-card";
import { EmptyState, InlineAlert } from "@/components/ui/feedback";
import { SlaStatusBadge } from "@/components/sla/SlaStatusBadge";
import { StatusBadge, TopicBadge, UrgencyBadge } from "@/components/urgency-badge";
import {
  ApiError,
  fetchAgentWorkload,
  fetchTicketHistory,
  fetchTicketStatusCounts,
  triageTicket,
} from "@/lib/api";
import {
  AgentWorkloadItem,
  SampleTicket,
  TOPIC_LABELS,
  TicketHistoryItem,
  TicketStatusCountsResponse,
  TicketTopic,
  TicketUrgency,
  TriageResponse,
  URGENCY_LABELS,
} from "@/lib/types";

const PRIMARY_DEMO_TICKET =
  "I was charged twice for my subscription this morning. I have attached the two transaction IDs. Please refund the duplicate payment.";

function formatDate(isoString: string): string {
  const date = new Date(isoString);
  if (Number.isNaN(date.getTime())) return isoString;
  return date.toLocaleString(undefined, {
    dateStyle: "medium",
    timeStyle: "short",
  });
}

export function AgentWorkspace() {
  const [ticketText, setTicketText] = useState("");
  const [selectedSampleId, setSelectedSampleId] = useState<string | null>(null);
  const [validationError, setValidationError] = useState<string | null>(null);
  const [apiError, setApiError] = useState<string | null>(null);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [useKnowledgeBase, setUseKnowledgeBase] = useState(true);
  const [replyLanguage, setReplyLanguage] = useState("");
  const [activeDraftOverride, setActiveDraftOverride] = useState<string | null>(null);
  const [result, setResult] = useState<TriageResponse | null>(null);
  const [samplesOpen, setSamplesOpen] = useState(false);

  const [recentTickets, setRecentTickets] = useState<TicketHistoryItem[]>([]);
  const [totalTickets, setTotalTickets] = useState<number | null>(null);
  const [workload, setWorkload] = useState<AgentWorkloadItem | null>(null);
  const [statusCounts, setStatusCounts] =
    useState<TicketStatusCountsResponse | null>(null);
  const [historyLoading, setHistoryLoading] = useState(true);
  const [historyError, setHistoryError] = useState<string | null>(null);

  const [searchQuery, setSearchQuery] = useState("");
  const [topicFilter, setTopicFilter] = useState<"all" | TicketTopic>("all");
  const [urgencyFilter, setUrgencyFilter] = useState<"all" | TicketUrgency>(
    "all"
  );

  const loadRecentTickets = useCallback(async () => {
    setHistoryLoading(true);
    setHistoryError(null);
    try {
      const [response, workloadRes, countsRes] = await Promise.all([
        fetchTicketHistory(1, 20),
        fetchAgentWorkload(),
        fetchTicketStatusCounts(),
      ]);
      setRecentTickets(response.items);
      setTotalTickets(response.total);
      setWorkload(workloadRes);
      setStatusCounts(countsRes);
    } catch (err) {
      setHistoryError(
        err instanceof ApiError
          ? err.message
          : "Unable to load recent tickets."
      );
    } finally {
      setHistoryLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadRecentTickets();
  }, [loadRecentTickets]);

  const filteredRecentTickets = useMemo(() => {
    const query = searchQuery.trim().toLowerCase();
    return recentTickets.filter((item) => {
      if (topicFilter !== "all" && item.topic !== topicFilter) return false;
      if (urgencyFilter !== "all" && item.urgency !== urgencyFilter)
        return false;
      if (
        query &&
        !item.ticket_id.toLowerCase().includes(query) &&
        !item.ticket_preview.toLowerCase().includes(query)
      ) {
        return false;
      }
      return true;
    });
  }, [recentTickets, searchQuery, topicFilter, urgencyFilter]);

  function handleTicketChange(nextValue: string) {
    setTicketText(nextValue);
    if (validationError && nextValue.trim().length > 0) {
      setValidationError(null);
    }
  }

  function handleNewTicket() {
    setTicketText("");
    setSelectedSampleId(null);
    setValidationError(null);
    setApiError(null);
    setResult(null);
  }

  function handleSelectSample(ticket: SampleTicket) {
    setTicketText(ticket.ticket_text);
    setSelectedSampleId(ticket.id);
    setValidationError(null);
    setApiError(null);
    setResult(null);
  }

  function handleLoadPrimaryDemo() {
    setTicketText(PRIMARY_DEMO_TICKET);
    setSelectedSampleId("TKT-001");
    setValidationError(null);
    setApiError(null);
    setResult(null);
  }

  async function handleAnalyze() {
    if (isSubmitting) return;

    const trimmed = ticketText.trim();
    if (!trimmed) {
      setValidationError(
        "Please paste or enter a support ticket before analyzing."
      );
      return;
    }

    if (trimmed.length > 10000) {
      setValidationError("Ticket text must be 10,000 characters or fewer.");
      return;
    }

    setValidationError(null);
    setApiError(null);
    setActiveDraftOverride(null);
    setIsSubmitting(true);

    try {
      const response = await triageTicket(
        trimmed,
        useKnowledgeBase,
        replyLanguage || undefined
      );
      setResult(response);
      void loadRecentTickets();
    } catch (err) {
      if (err instanceof ApiError) {
        setApiError(err.message);
      } else {
        setApiError("An unexpected error occurred while analyzing the ticket.");
      }
    } finally {
      setIsSubmitting(false);
    }
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4 rounded-lg border border-[#E4E7EC] bg-white px-5 py-4">
        <div>
          <h1 className="text-xl font-semibold tracking-tight text-[#17212B]">
            Support Triage Workspace
          </h1>
          <p className="mt-1 text-sm text-[#667085]">
            Analyze incoming customer requests, inspect urgency and summary
            fields, and review suggested draft replies before sending.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-3">
          {workload !== null && (
            <Link
              href="/agent/my-tickets"
              className="rounded-md border border-[#C5D7E5] bg-[#EEF4F8] px-3 py-1.5 text-xs hover:bg-[#dce8f0]"
            >
              <span className="text-[#1F4661]">Assigned workload: </span>
              <strong className="font-semibold tabular-nums text-[#17212B]">
                {workload.active_ticket_count} active
              </strong>
            </Link>
          )}
          {totalTickets !== null && (
            <div className="rounded-md border border-[#E4E7EC] bg-[#F7F8FA] px-3 py-1.5 text-xs">
              <span className="text-[#667085]">Saved tickets: </span>
              <strong className="font-semibold tabular-nums text-[#17212B]">
                {totalTickets}
              </strong>
            </div>
          )}
          <Link
            href="/history"
            className="inline-flex items-center gap-1.5 rounded-md border border-[#E4E7EC] bg-white px-3 py-2 text-xs font-semibold text-[#17212B] hover:bg-[#F2F4F7] focus:outline-none focus:ring-2 focus:ring-[#285779]"
          >
            <span>Open full history</span>
            <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
          </Link>
        </div>
      </div>

      {statusCounts && (
        <section
          aria-label="Assigned ticket status counts"
          className="grid grid-cols-2 gap-3 sm:grid-cols-5"
        >
          {[
            { label: "Open (Assigned)", value: statusCounts.open },
            { label: "In Progress", value: statusCounts.in_progress },
            {
              label: "Waiting for Customer",
              value: statusCounts.waiting_for_customer,
            },
            { label: "Resolved", value: statusCounts.resolved },
            { label: "Closed", value: statusCounts.closed },
          ].map((item) => (
            <Link
              key={item.label}
              href="/agent/my-tickets"
              className="rounded-lg border border-[#E4E7EC] bg-white px-4 py-3 transition-colors hover:border-[#285779]"
            >
              <p className="text-[11px] font-semibold uppercase tracking-wide text-[#667085]">
                {item.label}
              </p>
              <p className="mt-1 text-lg font-semibold tabular-nums text-[#17212B]">
                {item.value}
              </p>
            </Link>
          ))}
        </section>
      )}

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-12 lg:items-start">
        <div className="space-y-4 lg:col-span-5">
          <TicketInput
            value={ticketText}
            onChange={handleTicketChange}
            onSubmit={handleAnalyze}
            onNewTicket={handleNewTicket}
            onOpenSamples={() => setSamplesOpen(true)}
            onLoadPrimaryDemo={handleLoadPrimaryDemo}
            selectedSampleId={selectedSampleId}
            validationError={validationError}
            isSubmitting={isSubmitting}
          />

          <div className="space-y-3 rounded-lg border border-[#E4E7EC] bg-white px-4 py-3">
            <label className="flex cursor-pointer items-start gap-2.5">
              <input
                type="checkbox"
                checked={useKnowledgeBase}
                onChange={(e) => setUseKnowledgeBase(e.target.checked)}
                className="mt-0.5 h-4 w-4 rounded border-[#D0D5DD] text-[#285779] focus:ring-[#285779]"
              />
              <span className="text-xs">
                <span className="inline-flex items-center gap-1 font-semibold text-[#17212B]">
                  <BookOpen className="h-3.5 w-3.5 text-[#285779]" aria-hidden="true" />
                  <span>Use Knowledge Base (RAG)</span>
                </span>
                <span className="mt-0.5 block text-[#667085]">
                  Retrieve published policy &amp; FAQ documents to ground the reply draft with verified sources.
                </span>
              </span>
            </label>

            <div className="flex flex-wrap items-center justify-between gap-2 border-t border-[#E4E7EC] pt-2.5">
              <label
                htmlFor="workspace-reply-language"
                className="text-xs font-medium text-[#17212B]"
              >
                Suggested reply language
              </label>
              <select
                id="workspace-reply-language"
                value={replyLanguage}
                onChange={(e) => setReplyLanguage(e.target.value)}
                className="rounded-md border border-[#D0D5DD] bg-white px-2.5 py-1 text-xs text-[#17212B] focus:border-[#285779] focus:outline-none focus:ring-2 focus:ring-[#285779]/20"
              >
                <option value="">Auto (Customer&apos;s language)</option>
                <option value="en">English (en)</option>
                <option value="hi">Hindi (hi)</option>
                <option value="bn">Bengali (bn)</option>
                <option value="es">Spanish (es)</option>
                <option value="fr">French (fr)</option>
                <option value="de">German (de)</option>
              </select>
            </div>
          </div>

          {apiError && (
            <InlineAlert
              variant="error"
              title="Analysis failed"
              message={apiError}
            />
          )}
        </div>

        <div className="space-y-6 lg:col-span-7">
          {isSubmitting ? (
            <div className="rounded-lg border border-[#E4E7EC] bg-white p-6">
              <div className="animate-pulse space-y-4">
                <div className="h-5 w-40 rounded bg-[#E4E7EC]" />
                <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
                  <div className="h-16 rounded-md bg-[#F2F4F7]" />
                  <div className="h-16 rounded-md bg-[#F2F4F7]" />
                  <div className="h-16 rounded-md bg-[#F2F4F7]" />
                </div>
                <div className="h-24 rounded-md bg-[#F2F4F7]" />
                <div className="h-36 rounded-md bg-[#F2F4F7]" />
              </div>
            </div>
          ) : result ? (
            <>
              <TriageResultCard result={result} />
              {result.knowledge_assist && (
                <KnowledgeAssistPanel
                  assist={result.knowledge_assist}
                  onApplyDraft={
                    result.knowledge_assist.grounded
                      ? (draft) => setActiveDraftOverride(draft)
                      : undefined
                  }
                />
              )}
              <ReplyEditor
                initialDraft={
                  activeDraftOverride ??
                  (result.knowledge_assist?.grounded
                    ? result.knowledge_assist.answer
                    : result.draft_reply)
                }
              />
            </>
          ) : (
            <EmptyState
              icon={Inbox}
              title="Ready to analyze a support ticket"
              description="Enter a customer message on the left or pick a sample from the 30-ticket dataset, then run Analyze Ticket to inspect the classification and editable draft reply."
              actions={
                <>
                  <button
                    type="button"
                    onClick={handleLoadPrimaryDemo}
                    className="inline-flex items-center gap-1.5 rounded-md bg-[#285779] px-3.5 py-2 text-xs font-semibold text-white hover:bg-[#1F4661] focus:outline-none focus:ring-2 focus:ring-[#285779]"
                  >
                    <span>Load duplicate-charge example</span>
                    <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
                  </button>
                  <button
                    type="button"
                    onClick={() => setSamplesOpen(true)}
                    className="inline-flex items-center gap-1.5 rounded-md border border-[#E4E7EC] bg-white px-3.5 py-2 text-xs font-semibold text-[#17212B] hover:bg-[#F2F4F7] focus:outline-none focus:ring-2 focus:ring-[#285779]"
                  >
                    <span>Browse 30 sample tickets</span>
                  </button>
                </>
              }
            />
          )}
        </div>
      </div>

      <section
        aria-labelledby="recent-tickets-heading"
        className="rounded-lg border border-[#E4E7EC] bg-white"
      >
        <div className="flex flex-col gap-3 border-b border-[#E4E7EC] px-5 py-4 lg:flex-row lg:items-center lg:justify-between">
          <div>
            <h2
              id="recent-tickets-heading"
              className="text-base font-semibold text-[#17212B]"
            >
              Recent Tickets
            </h2>
            <p className="mt-0.5 text-xs text-[#667085]">
              Showing your latest saved ticket records. Filter below or open the
              full history table.
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <div className="relative">
              <Search
                className="pointer-events-none absolute left-2.5 top-2.5 h-3.5 w-3.5 text-[#667085]"
                aria-hidden="true"
              />
              <input
                type="search"
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                placeholder="Search ID or message..."
                aria-label="Search recent tickets"
                className="w-52 rounded-md border border-[#E4E7EC] bg-white py-1.5 pl-8 pr-3 text-xs text-[#17212B] placeholder:text-[#667085] focus:border-[#285779] focus:outline-none focus:ring-2 focus:ring-[#285779]/20"
              />
            </div>

            <select
              aria-label="Filter recent tickets by category"
              value={topicFilter}
              onChange={(e) =>
                setTopicFilter(e.target.value as "all" | TicketTopic)
              }
              className="rounded-md border border-[#E4E7EC] bg-white px-2.5 py-1.5 text-xs font-medium text-[#17212B] focus:border-[#285779] focus:outline-none focus:ring-2 focus:ring-[#285779]/20"
            >
              <option value="all">All categories</option>
              {(Object.keys(TOPIC_LABELS) as TicketTopic[]).map((topicKey) => (
                <option key={topicKey} value={topicKey}>
                  {TOPIC_LABELS[topicKey]}
                </option>
              ))}
            </select>

            <select
              aria-label="Filter recent tickets by urgency"
              value={urgencyFilter}
              onChange={(e) =>
                setUrgencyFilter(e.target.value as "all" | TicketUrgency)
              }
              className="rounded-md border border-[#E4E7EC] bg-white px-2.5 py-1.5 text-xs font-medium text-[#17212B] focus:border-[#285779] focus:outline-none focus:ring-2 focus:ring-[#285779]/20"
            >
              <option value="all">All urgencies</option>
              {(Object.keys(URGENCY_LABELS) as TicketUrgency[]).map((uKey) => (
                <option key={uKey} value={uKey}>
                  {URGENCY_LABELS[uKey]}
                </option>
              ))}
            </select>
          </div>
        </div>

        {historyError ? (
          <div className="p-4">
            <InlineAlert
              variant="error"
              title="Unable to load recent tickets"
              message={historyError}
              action={
                <button
                  type="button"
                  onClick={() => void loadRecentTickets()}
                  className="rounded-md border border-[#FECDCA] bg-white px-3 py-1 text-xs font-semibold text-[#B42318] hover:bg-[#FEF3F2]"
                >
                  Retry
                </button>
              }
            />
          </div>
        ) : historyLoading ? (
          <div className="p-8 text-center text-xs text-[#667085]">
            Loading recent tickets...
          </div>
        ) : recentTickets.length === 0 ? (
          <div className="p-8 text-center">
            <Ticket
              className="mx-auto h-6 w-6 text-[#667085]"
              aria-hidden="true"
            />
            <p className="mt-2 text-sm font-medium text-[#17212B]">
              No tickets analyzed yet
            </p>
            <p className="mt-1 text-xs text-[#667085]">
              Submit your first ticket above to save it to your workspace
              history.
            </p>
          </div>
        ) : filteredRecentTickets.length === 0 ? (
          <div className="p-8 text-center">
            <AlertCircle
              className="mx-auto h-6 w-6 text-[#667085]"
              aria-hidden="true"
            />
            <p className="mt-2 text-sm font-medium text-[#17212B]">
              No matching tickets
            </p>
            <p className="mt-1 text-xs text-[#667085]">
              Adjust your search text or category and urgency filters.
            </p>
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full divide-y divide-[#E4E7EC] text-left text-sm">
              <thead className="bg-[#F7F8FA] text-xs font-semibold uppercase tracking-wide text-[#667085]">
                <tr>
                  <th scope="col" className="px-4 py-3">
                    Ticket &amp; Preview
                  </th>
                  <th scope="col" className="px-4 py-3">
                    Category
                  </th>
                  <th scope="col" className="px-4 py-3">
                    Urgency
                  </th>
                  <th scope="col" className="px-4 py-3">
                    Status
                  </th>
                  <th scope="col" className="px-4 py-3">
                    SLA
                  </th>
                  <th scope="col" className="px-4 py-3">
                    Priority
                  </th>
                  <th scope="col" className="px-4 py-3">
                    Created
                  </th>
                  <th scope="col" className="px-4 py-3 text-right">
                    Action
                  </th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#E4E7EC] bg-white">
                {filteredRecentTickets.slice(0, 8).map((item) => (
                  <tr key={item.ticket_id} className="hover:bg-[#F7F8FA]">
                    <td className="max-w-md px-4 py-3">
                      <span className="font-mono text-xs font-medium text-[#667085]">
                        {item.ticket_id.slice(0, 8)}
                      </span>
                      <p className="mt-0.5 line-clamp-1 text-xs text-[#17212B]">
                        {item.ticket_preview}
                      </p>
                    </td>
                    <td className="whitespace-nowrap px-4 py-3">
                      <TopicBadge topic={item.topic} size="sm" />
                    </td>
                    <td className="whitespace-nowrap px-4 py-3">
                      <UrgencyBadge urgency={item.urgency} size="sm" />
                    </td>
                    <td className="whitespace-nowrap px-4 py-3">
                      <StatusBadge status={item.status ?? "open"} size="sm" />
                    </td>
                    <td className="whitespace-nowrap px-4 py-3">
                      <div className="flex flex-wrap items-center gap-1">
                        {item.first_response_sla_state && (
                          <SlaStatusBadge
                            state={item.first_response_sla_state}
                            labelPrefix="FR"
                            size="sm"
                          />
                        )}
                        {item.resolution_sla_state && (
                          <SlaStatusBadge
                            state={item.resolution_sla_state}
                            labelPrefix="Res"
                            size="sm"
                          />
                        )}
                      </div>
                    </td>
                    <td className="whitespace-nowrap px-4 py-3 text-xs font-semibold tabular-nums text-[#17212B]">
                      {item.priority_score} / 4
                    </td>
                    <td className="whitespace-nowrap px-4 py-3 text-xs tabular-nums text-[#667085]">
                      {formatDate(item.created_at)}
                    </td>
                    <td className="whitespace-nowrap px-4 py-3 text-right">
                      <Link
                        href={`/history/${encodeURIComponent(item.ticket_id)}`}
                        className="inline-flex items-center gap-1 rounded-md border border-[#E4E7EC] bg-white px-2.5 py-1 text-xs font-semibold text-[#17212B] hover:bg-[#F2F4F7] focus:outline-none focus:ring-2 focus:ring-[#285779]"
                      >
                        <Eye className="h-3.5 w-3.5" aria-hidden="true" />
                        <span>Inspect</span>
                      </Link>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>

      <SampleTicketPicker
        isOpen={samplesOpen}
        onClose={() => setSamplesOpen(false)}
        onSelect={handleSelectSample}
      />
    </div>
  );
}
