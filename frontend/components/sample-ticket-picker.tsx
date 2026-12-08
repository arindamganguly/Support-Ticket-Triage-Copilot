"use client";

import { useEffect, useMemo, useState } from "react";
import { AlertCircle, Search, ShieldAlert, X } from "lucide-react";
import { fetchSampleTickets } from "@/lib/api";
import {
  SampleTicket,
  TOPIC_LABELS,
  TicketTopic,
} from "@/lib/types";
import { TopicBadge, UrgencyBadge } from "./urgency-badge";

interface SampleTicketPickerProps {
  isOpen: boolean;
  onClose: () => void;
  onSelect: (ticket: SampleTicket) => void;
}

const TOPIC_FILTERS: Array<{ value: "all" | TicketTopic; label: string }> = [
  { value: "all", label: "All Topics" },
  { value: "billing", label: TOPIC_LABELS.billing },
  { value: "technical_issue", label: TOPIC_LABELS.technical_issue },
  { value: "account_access", label: TOPIC_LABELS.account_access },
  { value: "order_delivery", label: TOPIC_LABELS.order_delivery },
  { value: "cancellation", label: TOPIC_LABELS.cancellation },
  { value: "other", label: TOPIC_LABELS.other },
];

export function SampleTicketPicker({
  isOpen,
  onClose,
  onSelect,
}: SampleTicketPickerProps) {
  const [tickets, setTickets] = useState<SampleTicket[]>([]);
  const [datasetNote, setDatasetNote] = useState<string>("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [topicFilter, setTopicFilter] = useState<"all" | TicketTopic>("all");
  const [query, setQuery] = useState("");

  useEffect(() => {
    if (!isOpen) return;

    function onKeyDown(e: KeyboardEvent) {
      if (e.key === "Escape") onClose();
    }
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [isOpen, onClose]);

  useEffect(() => {
    if (!isOpen || tickets.length > 0) return;

    let active = true;
    setLoading(true);
    setError(null);

    fetchSampleTickets()
      .then((res) => {
        if (active) {
          setTickets(res.tickets);
          setDatasetNote(res.dataset_note);
        }
      })
      .catch((err) => {
        if (active) {
          setError(
            err instanceof Error
              ? err.message
              : "Failed to load sample tickets."
          );
        }
      })
      .finally(() => {
        if (active) setLoading(false);
      });

    return () => {
      active = false;
    };
  }, [isOpen, tickets.length]);

  const filteredTickets = useMemo(() => {
    const q = query.trim().toLowerCase();
    return tickets.filter((ticket) => {
      const matchesTopic =
        topicFilter === "all" || ticket.expected_topic === topicFilter;
      const matchesQuery =
        !q ||
        ticket.id.toLowerCase().includes(q) ||
        ticket.ticket_text.toLowerCase().includes(q);
      return matchesTopic && matchesQuery;
    });
  }, [tickets, topicFilter, query]);

  if (!isOpen) return null;

  return (
    <div
      className="fixed inset-0 z-50 flex justify-end bg-slate-900/40 backdrop-blur-[1px]"
      role="dialog"
      aria-modal="true"
      aria-labelledby="sample-drawer-title"
    >
      <div className="fixed inset-0" onClick={onClose} aria-hidden="true" />
      <div className="relative z-10 flex h-full w-full max-w-2xl flex-col bg-white shadow-xl">
        <div className="flex items-start justify-between border-b border-slate-200 px-5 py-4">
          <div>
            <h2
              id="sample-drawer-title"
              className="text-base font-semibold text-slate-900"
            >
              Sample Tickets ({tickets.length})
            </h2>
            <p className="mt-0.5 text-xs text-slate-500">
              {datasetNote ||
                "Select a synthetic ticket to populate the input form. Expected labels are shown below for demo and evaluation reference."}
            </p>
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close sample tickets drawer"
            className="rounded-lg p-1.5 text-slate-500 hover:bg-slate-100 hover:text-slate-700 focus:outline-none focus:ring-2 focus:ring-blue-600"
          >
            <X className="h-5 w-5" aria-hidden="true" />
          </button>
        </div>

        <div className="space-y-3 border-b border-slate-200 bg-slate-50 px-5 py-3">
          <div className="relative">
            <Search
              className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400"
              aria-hidden="true"
            />
            <input
              type="search"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="Search by ticket ID or text..."
              aria-label="Search sample tickets"
              className="w-full rounded-lg border border-slate-300 bg-white py-2 pl-9 pr-3 text-sm text-slate-900 placeholder:text-slate-400 focus:border-blue-600 focus:outline-none focus:ring-2 focus:ring-blue-600/20"
            />
          </div>

          <div className="flex flex-wrap gap-1.5">
            {TOPIC_FILTERS.map((filter) => {
              const active = topicFilter === filter.value;
              return (
                <button
                  key={filter.value}
                  type="button"
                  onClick={() => setTopicFilter(filter.value)}
                  className={`rounded-md px-2.5 py-1 text-xs font-medium transition-colors focus:outline-none focus:ring-2 focus:ring-[#285779] ${
                    active
                      ? "bg-[#285779] text-white"
                      : "border border-[#E4E7EC] bg-white text-[#667085] hover:bg-[#F2F4F7] hover:text-[#17212B]"
                  }`}
                >
                  {filter.label}
                </button>
              );
            })}
          </div>
        </div>

        <div className="flex-1 overflow-y-auto p-5">
          {loading ? (
            <p className="text-sm text-slate-500">Loading sample tickets…</p>
          ) : error ? (
            <div className="flex items-start gap-2 rounded-lg border border-rose-200 bg-rose-50 p-3 text-sm text-rose-800">
              <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
              <span>{error}</span>
            </div>
          ) : filteredTickets.length === 0 ? (
            <p className="text-sm text-slate-500">
              No sample tickets match your filter.
            </p>
          ) : (
            <ul className="space-y-3">
              {filteredTickets.map((ticket) => (
                <li key={ticket.id}>
                  <button
                    type="button"
                    onClick={() => {
                      onSelect(ticket);
                      onClose();
                    }}
                    className="w-full rounded-xl border border-slate-200 bg-white p-4 text-left transition-colors hover:border-blue-300 hover:bg-blue-50/30 focus:outline-none focus:ring-2 focus:ring-blue-600"
                  >
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <span className="font-mono text-xs font-semibold text-slate-700">
                        {ticket.id}
                      </span>
                      <div className="flex flex-wrap items-center gap-1.5">
                        <span className="text-[11px] font-medium uppercase tracking-wide text-slate-400">
                          Expected:
                        </span>
                        <TopicBadge topic={ticket.expected_topic} size="sm" />
                        <UrgencyBadge
                          urgency={ticket.expected_urgency}
                          size="sm"
                        />
                        {ticket.expected_human_review && (
                          <span className="inline-flex items-center gap-1 rounded border border-[#FEDF89] bg-[#FFFAEB] px-2 py-0.5 text-[11px] font-medium text-[#B54708]">
                            <ShieldAlert className="h-3 w-3" aria-hidden="true" />
                            <span>Review</span>
                          </span>
                        )}
                      </div>
                    </div>
                    <p className="mt-2 text-sm leading-relaxed text-slate-700">
                      {ticket.ticket_text}
                    </p>
                  </button>
                </li>
              ))}
            </ul>
          )}
        </div>
      </div>
    </div>
  );
}
