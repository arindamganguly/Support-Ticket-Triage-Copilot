"use client";

import { useEffect, useState } from "react";
import { AlertCircle, CheckCircle2, Loader2, Shield, UserCheck, X } from "lucide-react";
import { InlineAlert } from "@/components/ui/feedback";
import {
  ApiError,
  assignAdminTicket,
  fetchAdminAgentWorkload,
} from "@/lib/api";
import {
  AdminTicketItem,
  AgentWorkloadItem,
  AssignTicketResponse,
} from "@/lib/types";

interface AssignmentDialogProps {
  ticket: AdminTicketItem | null;
  onClose: () => void;
  onAssigned: (response: AssignTicketResponse) => void;
}

export function AssignmentDialog({
  ticket,
  onClose,
  onAssigned,
}: AssignmentDialogProps) {
  const [agents, setAgents] = useState<AgentWorkloadItem[]>([]);
  const [loadingAgents, setLoadingAgents] = useState(false);
  const [loadError, setLoadError] = useState<string | null>(null);

  const [selectedAgentId, setSelectedAgentId] = useState("");
  const [confirmReassign, setConfirmReassign] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [submitError, setSubmitError] = useState<string | null>(null);

  useEffect(() => {
    if (!ticket) return;
    let active = true;
    setSelectedAgentId(ticket.assigned_to_id ?? "");
    setConfirmReassign(false);
    setSubmitError(null);
    setLoadError(null);
    setLoadingAgents(true);

    fetchAdminAgentWorkload()
      .then((res) => {
        if (!active) return;
        setAgents(res.items);
        if (!ticket.assigned_to_id && res.items.length > 0) {
          setSelectedAgentId(res.items[0].agent_id);
        }
      })
      .catch((err) => {
        if (!active) return;
        setLoadError(
          err instanceof ApiError
            ? err.message
            : "Failed to load eligible active agents."
        );
      })
      .finally(() => {
        if (active) setLoadingAgents(false);
      });

    return () => {
      active = false;
    };
  }, [ticket]);

  useEffect(() => {
    if (!ticket) return;
    function handleKeyDown(event: KeyboardEvent) {
      if (event.key === "Escape" && !submitting) {
        onClose();
      }
    }
    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, [ticket, submitting, onClose]);

  if (!ticket) return null;

  const isExistingAssignment = Boolean(ticket.assigned_to_id);
  const isChangingAgent =
    isExistingAssignment &&
    Boolean(selectedAgentId) &&
    selectedAgentId !== ticket.assigned_to_id;
  const isUnchangedAgent =
    isExistingAssignment && selectedAgentId === ticket.assigned_to_id;
  const selectedAgent = agents.find((a) => a.agent_id === selectedAgentId);

  const needsReassignConfirmation = isChangingAgent && !confirmReassign;
  const canSubmit =
    !loadingAgents &&
    !submitting &&
    Boolean(selectedAgentId) &&
    !isUnchangedAgent &&
    !needsReassignConfirmation;

  async function handleConfirmSubmit() {
    if (!ticket || !canSubmit) return;
    setSubmitting(true);
    setSubmitError(null);
    try {
      const response = await assignAdminTicket(
        ticket.ticket_id,
        selectedAgentId,
        ticket.assigned_to_id ?? null
      );
      onAssigned(response);
    } catch (err) {
      setSubmitError(
        err instanceof ApiError
          ? err.message
          : "Unable to complete ticket assignment."
      );
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-labelledby="assign-ticket-dialog-title"
      className="fixed inset-0 z-50 flex items-center justify-center bg-[#17212B]/40 px-4"
    >
      <div className="w-full max-w-lg rounded-lg border border-[#E4E7EC] bg-white p-6 shadow-lg">
        <div className="flex items-start justify-between gap-3 border-b border-[#E4E7EC] pb-4">
          <div>
            <h2
              id="assign-ticket-dialog-title"
              className="text-base font-semibold text-[#17212B]"
            >
              {isExistingAssignment ? "Reassign Ticket" : "Assign Ticket"}
            </h2>
            <p className="mt-1 font-mono text-xs text-[#667085]">
              Ticket ID: {ticket.ticket_id}
            </p>
          </div>
          <button
            type="button"
            disabled={submitting}
            onClick={onClose}
            aria-label="Close assignment dialog"
            className="rounded-md p-1 text-[#667085] hover:bg-[#F2F4F7] hover:text-[#17212B] focus:outline-none focus:ring-2 focus:ring-[#285779] disabled:opacity-50"
          >
            <X className="h-4 w-4" aria-hidden="true" />
          </button>
        </div>

        <div className="mt-4 space-y-4">
          <div className="rounded-md border border-[#E4E7EC] bg-[#F7F8FA] p-3 text-xs">
            <p className="font-medium text-[#667085]">Ticket preview</p>
            <p className="mt-1 line-clamp-2 leading-relaxed text-[#17212B]">
              {ticket.ticket_preview}
            </p>
            <p className="mt-2 text-[#667085]">
              Current owner:{" "}
              <strong className="font-semibold text-[#17212B]">
                {ticket.assigned_agent
                  ? `${ticket.assigned_agent.name} (${ticket.assigned_agent.email})`
                  : "Not assigned"}
              </strong>
            </p>
          </div>

          {loadError && <InlineAlert variant="error" message={loadError} />}
          {submitError && <InlineAlert variant="error" message={submitError} />}

          {loadingAgents ? (
            <div className="flex items-center gap-2 py-4 text-xs text-[#667085]">
              <Loader2 className="h-4 w-4 animate-spin text-[#285779]" aria-hidden="true" />
              <span>Loading active agents and current workload...</span>
            </div>
          ) : agents.length === 0 ? (
            <div className="rounded-md border border-[#FEDF89] bg-[#FFFAEB] p-3 text-xs text-[#B54708]">
              No active, email-verified agent accounts are available to receive
              ticket assignments.
            </div>
          ) : (
            <div className="space-y-3">
              <div>
                <label
                  htmlFor="assign-agent-select"
                  className="block text-xs font-medium text-[#17212B]"
                >
                  Select active Agent
                </label>
                <select
                  id="assign-agent-select"
                  value={selectedAgentId}
                  disabled={submitting}
                  onChange={(e) => {
                    setSelectedAgentId(e.target.value);
                    setConfirmReassign(false);
                    setSubmitError(null);
                  }}
                  className="mt-1.5 block w-full rounded-md border border-[#E4E7EC] bg-white px-3 py-2 text-sm text-[#17212B] focus:border-[#285779] focus:outline-none focus:ring-2 focus:ring-[#285779]/20"
                >
                  <option value="" disabled>
                    Choose an active agent...
                  </option>
                  {agents.map((agent) => (
                    <option key={agent.agent_id} value={agent.agent_id}>
                      {agent.name} ({agent.email}) - {agent.active_ticket_count}{" "}
                      active
                    </option>
                  ))}
                </select>
              </div>

              {selectedAgent && (
                <div className="flex items-center justify-between rounded-md border border-[#E4E7EC] bg-[#F7F8FA] px-3 py-2 text-xs text-[#667085]">
                  <span className="inline-flex items-center gap-1.5">
                    <UserCheck className="h-3.5 w-3.5 text-[#285779]" aria-hidden="true" />
                    <span>
                      Current active workload:{" "}
                      <strong className="tabular-nums text-[#17212B]">
                        {selectedAgent.active_ticket_count}
                      </strong>
                    </span>
                  </span>
                  <span className="tabular-nums">
                    {selectedAgent.open_count} open / {selectedAgent.in_progress_count}{" "}
                    in progress / {selectedAgent.waiting_for_customer_count} waiting
                  </span>
                </div>
              )}

              {isUnchangedAgent && (
                <div className="flex items-center gap-2 rounded-md border border-[#E4E7EC] bg-[#F7F8FA] px-3 py-2 text-xs text-[#667085]">
                  <AlertCircle className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
                  <span>
                    This ticket is already assigned to {ticket.assigned_agent?.name}.
                    Choose a different agent to reassign.
                  </span>
                </div>
              )}

              {isChangingAgent && selectedAgent && ticket.assigned_agent && (
                <div className="space-y-2.5 rounded-md border border-[#FEDF89] bg-[#FFFAEB] p-3 text-xs text-[#B54708]">
                  <div className="flex items-start gap-2">
                    <Shield className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
                    <div>
                      <p className="font-semibold">Confirm reassignment</p>
                      <p className="mt-0.5">
                        Transfer ownership from{" "}
                        <strong>{ticket.assigned_agent.name}</strong> to{" "}
                        <strong>{selectedAgent.name}</strong>. Both the previous
                        and new owner will be recorded in assignment history.
                      </p>
                    </div>
                  </div>
                  <label className="flex items-center gap-2 font-medium text-[#17212B]">
                    <input
                      type="checkbox"
                      checked={confirmReassign}
                      disabled={submitting}
                      onChange={(e) => setConfirmReassign(e.target.checked)}
                      className="h-4 w-4 rounded border-[#D0D5DD] text-[#285779] focus:ring-[#285779]"
                    />
                    <span>I confirm this reassignment</span>
                  </label>
                </div>
              )}
            </div>
          )}
        </div>

        <div className="mt-6 flex items-center justify-end gap-2 border-t border-[#E4E7EC] pt-4">
          <button
            type="button"
            disabled={submitting}
            onClick={onClose}
            className="rounded-md border border-[#E4E7EC] bg-white px-3.5 py-2 text-xs font-semibold text-[#17212B] hover:bg-[#F2F4F7] focus:outline-none focus:ring-2 focus:ring-[#285779] disabled:opacity-50"
          >
            Cancel
          </button>
          <button
            type="button"
            disabled={!canSubmit}
            onClick={() => void handleConfirmSubmit()}
            className="inline-flex items-center gap-1.5 rounded-md bg-[#285779] px-4 py-2 text-xs font-semibold text-white hover:bg-[#1F4661] focus:outline-none focus:ring-2 focus:ring-[#285779] disabled:cursor-not-allowed disabled:opacity-50"
          >
            {submitting ? (
              <>
                <Loader2 className="h-3.5 w-3.5 animate-spin" aria-hidden="true" />
                <span>Saving...</span>
              </>
            ) : (
              <>
                <CheckCircle2 className="h-3.5 w-3.5" aria-hidden="true" />
                <span>
                  {isExistingAssignment ? "Confirm Reassignment" : "Confirm Assignment"}
                </span>
              </>
            )}
          </button>
        </div>
      </div>
    </div>
  );
}
