"use client";

import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { useCallback, useEffect, useState } from "react";
import {
  ArrowLeft,
  ChevronLeft,
  ChevronRight,
  Eye,
  Loader2,
  RefreshCw,
  Search,
  ShieldAlert,
  Ticket,
  UserCheck,
  UserPlus,
  X,
} from "lucide-react";
import { SlaDeadline } from "@/components/sla/SlaDeadline";
import { SlaStatusBadge } from "@/components/sla/SlaStatusBadge";
import { AssignmentDialog } from "@/components/tickets/AssignmentDialog";
import { InlineAlert } from "@/components/ui/feedback";
import {
  StatusBadge,
  TopicBadge,
  UrgencyBadge,
} from "@/components/urgency-badge";
import { ApiError, fetchAdminTickets } from "@/lib/api";
import {
  AdminTicketItem,
  AdminTicketsListResponse,
  AssignTicketResponse,
  AssignmentFilter,
  STATUS_LABELS,
  TOPIC_LABELS,
  TicketStatus,
  TicketUrgency,
  URGENCY_LABELS,
} from "@/lib/types";

function formatDate(isoString: string): string {
  const date = new Date(isoString);
  if (Number.isNaN(date.getTime())) return isoString;
  return date.toLocaleString(undefined, {
    dateStyle: "medium",
    timeStyle: "short",
  });
}

const ASSIGNMENT_TABS: Array<{ value: AssignmentFilter; label: string }> = [
  { value: "all", label: "All" },
  { value: "unassigned", label: "Unassigned" },
  { value: "assigned", label: "Assigned" },
];

export function AdminTicketsList() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const assignedToIdParam = searchParams.get("assigned_to_id") ?? "";
  const statusParam = searchParams.get("status") ?? "";

  const [data, setData] = useState<AdminTicketsListResponse | null>(null);
  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState(10);
  const [assignmentFilter, setAssignmentFilter] = useState<AssignmentFilter>(
    assignedToIdParam ? "assigned" : "all"
  );
  const [statusFilter, setStatusFilter] = useState<"all" | TicketStatus>(
    statusParam && statusParam in STATUS_LABELS
      ? (statusParam as TicketStatus)
      : "all"
  );
  const [urgencyFilter, setUrgencyFilter] = useState<"all" | TicketUrgency>(
    "all"
  );
  const [searchInput, setSearchInput] = useState("");
  const [searchQuery, setSearchQuery] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [successMessage, setSuccessMessage] = useState<string | null>(null);
  const [selectedTicket, setSelectedTicket] = useState<AdminTicketItem | null>(
    null
  );

  useEffect(() => {
    if (assignedToIdParam) {
      setAssignmentFilter("assigned");
      setPage(1);
    }
  }, [assignedToIdParam]);

  useEffect(() => {
    if (statusParam && statusParam in STATUS_LABELS) {
      setStatusFilter(statusParam as TicketStatus);
      setPage(1);
    }
  }, [statusParam]);

  const loadTickets = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await fetchAdminTickets(page, pageSize, {
        assignment: assignmentFilter,
        status: statusFilter,
        urgency: urgencyFilter,
        assignedToId: assignedToIdParam || undefined,
        search: searchQuery,
      });
      setData(res);
    } catch (err) {
      setError(
        err instanceof ApiError
          ? err.message
          : "Failed to load organization ticket list."
      );
    } finally {
      setLoading(false);
    }
  }, [
    page,
    pageSize,
    assignmentFilter,
    statusFilter,
    urgencyFilter,
    assignedToIdParam,
    searchQuery,
  ]);

  useEffect(() => {
    void loadTickets();
  }, [loadTickets]);

  function handleSearchSubmit(event: React.FormEvent) {
    event.preventDefault();
    setPage(1);
    setSearchQuery(searchInput.trim());
  }

  function handleClearAssignedAgentFilter() {
    setAssignmentFilter("all");
    setPage(1);
    router.replace("/admin/tickets");
  }

  function handleTicketAssigned(response: AssignTicketResponse) {
    setSelectedTicket(null);
    setSuccessMessage(response.message);
    void loadTickets();
  }

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-4 rounded-lg border border-[#E4E7EC] bg-white px-5 py-4">
        <div>
          <Link
            href="/admin"
            className="inline-flex items-center gap-1 text-xs font-medium text-[#285779] hover:text-[#1F4661] hover:underline"
          >
            <ArrowLeft className="h-3.5 w-3.5" aria-hidden="true" />
            <span>Back to Admin Dashboard</span>
          </Link>
          <h1 className="mt-2 text-xl font-semibold tracking-tight text-[#17212B]">
            Ticket Management
          </h1>
          <p className="mt-1 text-sm text-[#667085]">
            Review incoming support tickets and assign ownership to an active
            agent.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <Link
            href="/admin/agents"
            className="inline-flex items-center gap-1.5 rounded-md border border-[#E4E7EC] bg-white px-3 py-2 text-xs font-semibold text-[#17212B] hover:bg-[#F2F4F7] focus:outline-none focus:ring-2 focus:ring-[#285779]"
          >
            <UserCheck className="h-3.5 w-3.5 text-[#285779]" aria-hidden="true" />
            <span>Agent Workload</span>
          </Link>
          <button
            type="button"
            onClick={() => void loadTickets()}
            disabled={loading}
            className="inline-flex items-center gap-1.5 rounded-md border border-[#E4E7EC] bg-white px-3 py-2 text-xs font-semibold text-[#17212B] hover:bg-[#F2F4F7] focus:outline-none focus:ring-2 focus:ring-[#285779] disabled:opacity-50"
          >
            <RefreshCw
              className={`h-3.5 w-3.5 ${loading ? "animate-spin" : ""}`}
              aria-hidden="true"
            />
            <span>Refresh</span>
          </button>
        </div>
      </div>

      {successMessage && (
        <InlineAlert
          variant="success"
          message={successMessage}
          action={
            <button
              type="button"
              onClick={() => setSuccessMessage(null)}
              className="text-xs font-semibold text-[#067647] hover:underline"
            >
              Dismiss
            </button>
          }
        />
      )}

      {error && (
        <InlineAlert
          variant="error"
          message={error}
          action={
            <button
              type="button"
              onClick={() => void loadTickets()}
              className="rounded-md border border-[#FECDCA] bg-white px-3 py-1 text-xs font-semibold text-[#B42318] hover:bg-[#FEF3F2]"
            >
              Retry
            </button>
          }
        />
      )}

      <div className="overflow-hidden rounded-lg border border-[#E4E7EC] bg-white">
        <div className="flex flex-col gap-3 border-b border-[#E4E7EC] px-5 py-3.5">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div
              role="tablist"
              aria-label="Assignment status filter"
              className="inline-flex rounded-md border border-[#E4E7EC] bg-[#F7F8FA] p-0.5"
            >
              {ASSIGNMENT_TABS.map((tab) => {
                const active = assignmentFilter === tab.value;
                return (
                  <button
                    key={tab.value}
                    type="button"
                    role="tab"
                    aria-selected={active}
                    onClick={() => {
                      setAssignmentFilter(tab.value);
                      setPage(1);
                    }}
                    className={`rounded px-3 py-1 text-xs font-semibold transition-colors focus:outline-none focus:ring-2 focus:ring-[#285779] ${
                      active
                        ? "bg-[#285779] text-white"
                        : "text-[#667085] hover:text-[#17212B]"
                    }`}
                  >
                    {tab.label}
                  </button>
                );
              })}
            </div>

            <div className="flex items-center gap-2 text-xs font-medium text-[#667085]">
              <Ticket className="h-4 w-4 text-[#667085]" aria-hidden="true" />
              <span className="tabular-nums">
                {data
                  ? `${data.total} ticket${data.total === 1 ? "" : "s"} matched`
                  : "Loading tickets..."}
              </span>
            </div>
          </div>

          <div className="flex flex-wrap items-center justify-between gap-3">
            <form
              onSubmit={handleSearchSubmit}
              className="flex flex-wrap items-center gap-2"
            >
              <div className="relative">
                <Search
                  className="pointer-events-none absolute left-2.5 top-2 h-3.5 w-3.5 text-[#667085]"
                  aria-hidden="true"
                />
                <input
                  type="search"
                  value={searchInput}
                  onChange={(e) => {
                    setSearchInput(e.target.value);
                    if (!e.target.value.trim() && searchQuery) {
                      setPage(1);
                      setSearchQuery("");
                    }
                  }}
                  placeholder="Search ticket ID or message..."
                  aria-label="Search tickets"
                  className="w-56 rounded-md border border-[#E4E7EC] bg-white py-1.5 pl-8 pr-2.5 text-xs text-[#17212B] placeholder:text-[#667085] focus:border-[#285779] focus:outline-none"
                />
              </div>
              <button
                type="submit"
                className="rounded-md border border-[#E4E7EC] bg-white px-2.5 py-1.5 text-xs font-semibold text-[#17212B] hover:bg-[#F2F4F7]"
              >
                Search
              </button>
            </form>

            <div className="flex flex-wrap items-center gap-2">
              {assignedToIdParam && (
                <button
                  type="button"
                  onClick={handleClearAssignedAgentFilter}
                  className="inline-flex items-center gap-1 rounded border border-[#C5D7E5] bg-[#EEF4F8] px-2.5 py-1 text-xs font-medium text-[#1F4661] hover:bg-[#dce8f0]"
                >
                  <span>Filtered to selected agent</span>
                  <X className="h-3.5 w-3.5" aria-hidden="true" />
                </button>
              )}

              <select
                aria-label="Filter tickets by status"
                value={statusFilter}
                onChange={(e) => {
                  setPage(1);
                  setStatusFilter(e.target.value as "all" | TicketStatus);
                }}
                className="rounded-md border border-[#E4E7EC] bg-white px-2.5 py-1.5 text-xs font-medium text-[#17212B] focus:border-[#285779] focus:outline-none"
              >
                <option value="all">All statuses</option>
                {(Object.keys(STATUS_LABELS) as TicketStatus[]).map((key) => (
                  <option key={key} value={key}>
                    {STATUS_LABELS[key]}
                  </option>
                ))}
              </select>

              <select
                aria-label="Filter tickets by urgency"
                value={urgencyFilter}
                onChange={(e) => {
                  setPage(1);
                  setUrgencyFilter(e.target.value as "all" | TicketUrgency);
                }}
                className="rounded-md border border-[#E4E7EC] bg-white px-2.5 py-1.5 text-xs font-medium text-[#17212B] focus:border-[#285779] focus:outline-none"
              >
                <option value="all">All urgencies</option>
                {(Object.keys(URGENCY_LABELS) as TicketUrgency[]).map((key) => (
                  <option key={key} value={key}>
                    {URGENCY_LABELS[key]}
                  </option>
                ))}
              </select>

              <label className="flex items-center gap-1.5 text-xs text-[#667085]">
                <span>Rows:</span>
                <select
                  value={pageSize}
                  onChange={(event) => {
                    setPage(1);
                    setPageSize(Number(event.target.value));
                  }}
                  className="rounded-md border border-[#E4E7EC] bg-white px-2 py-1 text-xs font-medium text-[#17212B] focus:border-[#285779] focus:outline-none"
                >
                  <option value={10}>10</option>
                  <option value={25}>25</option>
                  <option value={50}>50</option>
                </select>
              </label>
            </div>
          </div>
        </div>

        {loading && !data ? (
          <div className="flex min-h-[220px] items-center justify-center p-8">
            <div className="text-center">
              <Loader2
                className="mx-auto h-6 w-6 animate-spin text-[#285779]"
                aria-hidden="true"
              />
              <p className="mt-2 text-sm text-[#667085]">
                Loading ticket queue...
              </p>
            </div>
          </div>
        ) : data && data.items.length === 0 ? (
          <div className="p-10 text-center">
            <Ticket
              className="mx-auto h-8 w-8 text-[#667085]"
              aria-hidden="true"
            />
            <p className="mt-2 text-sm font-medium text-[#17212B]">
              No tickets match the current view
            </p>
            <p className="mt-1 text-xs text-[#667085]">
              Adjust the assignment tab, search term, or filters above.
            </p>
          </div>
        ) : data ? (
          <>
            <div className="hidden overflow-x-auto lg:block">
              <table className="min-w-full divide-y divide-[#E4E7EC] text-left text-sm">
                <thead className="bg-[#F7F8FA] text-xs font-semibold uppercase tracking-wide text-[#667085]">
                  <tr>
                    <th className="px-5 py-3">Ticket ID &amp; Preview</th>
                    <th className="px-4 py-3">Category</th>
                    <th className="px-4 py-3">Urgency</th>
                    <th className="px-4 py-3">Status</th>
                    <th className="px-4 py-3">SLA Status</th>
                    <th className="px-4 py-3">Assigned Agent</th>
                    <th className="px-4 py-3">Created</th>
                    <th className="px-5 py-3 text-right">Action</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#E4E7EC] bg-white">
                  {data.items.map((item) => {
                    const isTerminal =
                      item.status === "resolved" || item.status === "closed";
                    return (
                      <tr
                        key={item.ticket_id}
                        className="align-top hover:bg-[#F7F8FA]"
                      >
                        <td className="max-w-sm px-5 py-3.5">
                          <div className="flex flex-wrap items-center gap-2 text-xs">
                            <span
                              className="font-mono font-semibold text-[#17212B]"
                              title={item.ticket_id}
                            >
                              {item.ticket_id.slice(0, 8)}...
                            </span>
                            {item.human_review_required && (
                              <span className="inline-flex items-center gap-1 rounded border border-[#FEDF89] bg-[#FFFAEB] px-2 py-0.5 text-[11px] font-medium text-[#B54708]">
                                <ShieldAlert
                                  className="h-3 w-3"
                                  aria-hidden="true"
                                />
                                <span>Review</span>
                              </span>
                            )}
                          </div>
                          <p className="mt-1 line-clamp-2 text-xs leading-relaxed text-[#667085]">
                            {item.ticket_preview}
                          </p>
                          <p className="mt-1 text-[11px] text-[#667085]">
                            Submitted by{" "}
                            <span className="font-medium text-[#17212B]">
                              {item.owner_name ?? item.owner_email ?? "Unknown"}
                            </span>
                          </p>
                        </td>

                        <td className="whitespace-nowrap px-4 py-3.5">
                          <TopicBadge topic={item.topic} size="sm" />
                          <p className="mt-1 text-[11px] text-[#667085]">
                            {TOPIC_LABELS[item.topic]}
                          </p>
                        </td>

                        <td className="whitespace-nowrap px-4 py-3.5">
                          <UrgencyBadge urgency={item.urgency} size="sm" />
                        </td>

                        <td className="whitespace-nowrap px-4 py-3.5">
                          <StatusBadge status={item.status} size="sm" />
                        </td>

                        <td className="whitespace-nowrap px-4 py-3.5">
                          <div className="space-y-1.5">
                            {item.first_response_sla_state && (
                              <div>
                                <SlaStatusBadge
                                  state={item.first_response_sla_state}
                                  labelPrefix="FR"
                                  size="sm"
                                />
                              </div>
                            )}
                            {item.resolution_sla_state && (
                              <div>
                                <SlaStatusBadge
                                  state={item.resolution_sla_state}
                                  labelPrefix="Res"
                                  size="sm"
                                />
                              </div>
                            )}
                            {item.resolution_due_at && (
                              <SlaDeadline
                                dueAt={item.resolution_due_at}
                                state={item.resolution_sla_state}
                                compact
                              />
                            )}
                          </div>
                        </td>

                        <td className="px-4 py-3.5 text-xs">
                          {item.assigned_agent ? (
                            <div>
                              <p className="font-semibold text-[#17212B]">
                                {item.assigned_agent.name}
                              </p>
                              <p className="text-[#667085]">
                                {item.assigned_agent.email}
                              </p>
                            </div>
                          ) : (
                            <span className="inline-flex rounded border border-[#E4E7EC] bg-[#F7F8FA] px-2 py-0.5 text-xs font-medium text-[#667085]">
                              Not assigned
                            </span>
                          )}
                        </td>

                        <td className="whitespace-nowrap px-4 py-3.5 text-xs tabular-nums text-[#667085]">
                          {formatDate(item.created_at)}
                        </td>

                        <td className="whitespace-nowrap px-5 py-3.5 text-right">
                          <div className="inline-flex items-center gap-2">
                            <button
                              type="button"
                              disabled={isTerminal}
                              onClick={() => setSelectedTicket(item)}
                              title={
                                isTerminal
                                  ? "Resolved or closed tickets cannot be reassigned"
                                  : item.assigned_agent
                                    ? "Reassign ticket to another active agent"
                                    : "Assign ticket to an active agent"
                              }
                              className="inline-flex items-center gap-1.5 rounded-md bg-[#285779] px-3 py-1.5 text-xs font-semibold text-white hover:bg-[#1F4661] focus:outline-none focus:ring-2 focus:ring-[#285779] disabled:cursor-not-allowed disabled:opacity-45"
                            >
                              <UserPlus
                                className="h-3.5 w-3.5"
                                aria-hidden="true"
                              />
                              <span>
                                {item.assigned_agent ? "Reassign" : "Assign"}
                              </span>
                            </button>

                            <Link
                              href={`/history/${encodeURIComponent(item.ticket_id)}?from=admin`}
                              className="inline-flex items-center gap-1 rounded-md border border-[#E4E7EC] bg-white px-2.5 py-1.5 text-xs font-semibold text-[#17212B] hover:bg-[#F2F4F7] focus:outline-none focus:ring-2 focus:ring-[#285779]"
                            >
                              <Eye className="h-3.5 w-3.5" aria-hidden="true" />
                              <span>Inspect</span>
                            </Link>
                          </div>
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>

            <div className="divide-y divide-[#E4E7EC] lg:hidden">
              {data.items.map((item) => {
                const isTerminal =
                  item.status === "resolved" || item.status === "closed";
                return (
                  <article key={item.ticket_id} className="space-y-3 p-4">
                    <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
                      <span className="font-mono font-semibold text-[#17212B]">
                        {item.ticket_id.slice(0, 8)}...
                      </span>
                      <span className="tabular-nums text-[#667085]">
                        {formatDate(item.created_at)}
                      </span>
                    </div>
                    <p className="line-clamp-2 text-xs leading-relaxed text-[#17212B]">
                      {item.ticket_preview}
                    </p>
                    <div className="flex flex-wrap items-center gap-1.5">
                      <TopicBadge topic={item.topic} size="sm" />
                      <UrgencyBadge urgency={item.urgency} size="sm" />
                      <StatusBadge status={item.status} size="sm" />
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
                    <p className="text-xs text-[#667085]">
                      Assigned:{" "}
                      <strong className="text-[#17212B]">
                        {item.assigned_agent
                          ? item.assigned_agent.name
                          : "Not assigned"}
                      </strong>
                    </p>
                    <div className="flex items-center gap-2 pt-1">
                      <button
                        type="button"
                        disabled={isTerminal}
                        onClick={() => setSelectedTicket(item)}
                        className="inline-flex flex-1 items-center justify-center gap-1.5 rounded-md bg-[#285779] px-3 py-1.5 text-xs font-semibold text-white hover:bg-[#1F4661] disabled:opacity-45"
                      >
                        <UserPlus className="h-3.5 w-3.5" aria-hidden="true" />
                        <span>
                          {item.assigned_agent ? "Reassign" : "Assign"}
                        </span>
                      </button>
                      <Link
                        href={`/history/${encodeURIComponent(item.ticket_id)}?from=admin`}
                        className="inline-flex flex-1 items-center justify-center gap-1.5 rounded-md border border-[#E4E7EC] bg-white px-3 py-1.5 text-xs font-semibold text-[#17212B] hover:bg-[#F2F4F7]"
                      >
                        <Eye className="h-3.5 w-3.5" aria-hidden="true" />
                        <span>Inspect</span>
                      </Link>
                    </div>
                  </article>
                );
              })}
            </div>
          </>
        ) : null}

        {data && data.total_pages > 0 && (
          <div className="flex flex-wrap items-center justify-between gap-3 border-t border-[#E4E7EC] bg-[#F7F8FA] px-5 py-3 text-xs text-[#667085]">
            <span>
              Page{" "}
              <strong className="tabular-nums text-[#17212B]">
                {data.page}
              </strong>{" "}
              of{" "}
              <strong className="tabular-nums text-[#17212B]">
                {data.total_pages}
              </strong>
            </span>
            <div className="flex items-center gap-2">
              <button
                type="button"
                disabled={page <= 1 || loading}
                onClick={() => setPage((prev) => Math.max(1, prev - 1))}
                className="inline-flex items-center gap-1 rounded-md border border-[#E4E7EC] bg-white px-2.5 py-1 font-semibold text-[#17212B] hover:bg-[#F2F4F7] disabled:cursor-not-allowed disabled:opacity-50"
              >
                <ChevronLeft className="h-3.5 w-3.5" aria-hidden="true" />
                <span>Previous</span>
              </button>
              <button
                type="button"
                disabled={page >= data.total_pages || loading}
                onClick={() =>
                  setPage((prev) => Math.min(data.total_pages, prev + 1))
                }
                className="inline-flex items-center gap-1 rounded-md border border-[#E4E7EC] bg-white px-2.5 py-1 font-semibold text-[#17212B] hover:bg-[#F2F4F7] disabled:cursor-not-allowed disabled:opacity-50"
              >
                <span>Next</span>
                <ChevronRight className="h-3.5 w-3.5" aria-hidden="true" />
              </button>
            </div>
          </div>
        )}
      </div>

      <AssignmentDialog
        ticket={selectedTicket}
        onClose={() => setSelectedTicket(null)}
        onAssigned={handleTicketAssigned}
      />
    </div>
  );
}
