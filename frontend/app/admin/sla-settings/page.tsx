"use client";

import { useCallback, useEffect, useState } from "react";
import { CheckCircle2, Info, RefreshCw, Save, ShieldAlert } from "lucide-react";
import { ProtectedRoute } from "@/components/auth/ProtectedRoute";
import { UrgencyBadge } from "@/components/urgency-badge";
import { formatMinutesCompact } from "@/components/sla/SlaDeadline";
import { fetchSlaPolicies, runAdminSlaCheck, updateSlaPolicy } from "@/lib/api";
import { SLAPolicyItem, TicketUrgency } from "@/lib/types";

interface PolicyDraft {
  firstResponseMinutes: string;
  resolutionMinutes: string;
  warningThresholdPercent: string;
  isActive: boolean;
}

export default function AdminSlaSettingsPage() {
  return (
    <ProtectedRoute allowedRoles={["admin"]}>
      <AdminSlaSettingsContent />
    </ProtectedRoute>
  );
}

function AdminSlaSettingsContent() {
  const [policies, setPolicies] = useState<SLAPolicyItem[]>([]);
  const [drafts, setDrafts] = useState<Record<string, PolicyDraft>>({});
  const [loading, setLoading] = useState(true);
  const [savingUrgency, setSavingUrgency] = useState<TicketUrgency | null>(null);
  const [checkingEscalations, setCheckingEscalations] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [feedback, setFeedback] = useState<string | null>(null);

  const loadPolicies = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const response = await fetchSlaPolicies();
      setPolicies(response.items);
      const nextDrafts: Record<string, PolicyDraft> = {};
      for (const item of response.items) {
        nextDrafts[item.urgency] = {
          firstResponseMinutes: String(item.first_response_minutes),
          resolutionMinutes: String(item.resolution_minutes),
          warningThresholdPercent: String(item.warning_threshold_percent),
          isActive: item.is_active,
        };
      }
      setDrafts(nextDrafts);
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Failed to load SLA policies."
      );
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadPolicies();
  }, [loadPolicies]);

  function updateDraft(urgency: TicketUrgency, patch: Partial<PolicyDraft>) {
    setDrafts((prev) => ({
      ...prev,
      [urgency]: {
        ...prev[urgency],
        ...patch,
      },
    }));
  }

  async function handleSave(urgency: TicketUrgency) {
    const draft = drafts[urgency];
    if (!draft) return;

    const firstResp = Number(draft.firstResponseMinutes);
    const resolution = Number(draft.resolutionMinutes);
    const warningPct = Number(draft.warningThresholdPercent);

    if (
      !Number.isInteger(firstResp) ||
      firstResp < 1 ||
      firstResp > 10080
    ) {
      setError(
        `First response target for ${urgency} must be an integer between 1 and 10,080 minutes.`
      );
      return;
    }
    if (
      !Number.isInteger(resolution) ||
      resolution < 1 ||
      resolution > 43200
    ) {
      setError(
        `Resolution target for ${urgency} must be an integer between 1 and 43,200 minutes.`
      );
      return;
    }
    if (firstResp > resolution) {
      setError(
        `First response target (${firstResp}m) cannot exceed resolution target (${resolution}m) for ${urgency}.`
      );
      return;
    }
    if (
      !Number.isInteger(warningPct) ||
      warningPct < 1 ||
      warningPct > 90
    ) {
      setError(
        `Warning threshold for ${urgency} must be an integer between 1% and 90%.`
      );
      return;
    }

    setSavingUrgency(urgency);
    setError(null);
    setFeedback(null);
    try {
      const updated = await updateSlaPolicy(urgency, {
        first_response_minutes: firstResp,
        resolution_minutes: resolution,
        warning_threshold_percent: warningPct,
        is_active: draft.isActive,
      });
      setPolicies((prev) =>
        prev.map((row) => (row.urgency === urgency ? updated : row))
      );
      setFeedback(
        `Saved ${urgency.toUpperCase()} SLA policy (${firstResp}m first response / ${resolution}m resolution). Applies to newly created tickets.`
      );
    } catch (err) {
      setError(
        err instanceof Error ? err.message : `Failed to update ${urgency} SLA.`
      );
    } finally {
      setSavingUrgency(null);
    }
  }

  async function handleRunEscalationCheck() {
    setCheckingEscalations(true);
    setError(null);
    setFeedback(null);
    try {
      const result = await runAdminSlaCheck();
      setFeedback(
        `Escalation check finished: evaluated ${result.evaluated_tickets} active tickets, recorded ${result.events_created} events, sent ${result.notifications_created} notifications.`
      );
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "Failed to run SLA escalation check."
      );
    } finally {
      setCheckingEscalations(false);
    }
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <h1 className="text-xl font-semibold tracking-tight text-[#17212b]">
            SLA Policy Settings
          </h1>
          <p className="mt-1 text-sm text-[#667085]">
            Configure first-response targets, resolution deadlines, and risk warning thresholds per ticket urgency.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            onClick={() => void handleRunEscalationCheck()}
            disabled={checkingEscalations}
            className="inline-flex items-center gap-1.5 rounded-md border border-[#C5D7E5] bg-[#EEF4F8] px-3 py-2 text-xs font-medium text-[#1F4661] hover:bg-[#dce9f2] disabled:opacity-50"
          >
            <RefreshCw
              className={`h-3.5 w-3.5 ${checkingEscalations ? "animate-spin" : ""}`}
            />
            <span>
              {checkingEscalations ? "Checking SLAs..." : "Run SLA Check Now"}
            </span>
          </button>
          <button
            type="button"
            onClick={() => void loadPolicies()}
            disabled={loading}
            className="inline-flex items-center gap-1.5 rounded-md border border-[#d0d5dd] bg-white px-3 py-2 text-xs font-medium text-[#344054] hover:bg-[#f9fafb] disabled:opacity-50"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${loading ? "animate-spin" : ""}`} />
            <span>Reload</span>
          </button>
        </div>
      </div>

      <div className="flex items-start gap-2.5 rounded-lg border border-[#C5D7E5] bg-[#EEF4F8] px-4 py-3 text-xs text-[#1F4661]">
        <Info className="mt-0.5 h-4 w-4 shrink-0" />
        <div className="space-y-1">
          <p className="font-semibold">Policy Scope &amp; Version 1 Clock Behavior</p>
          <p>
            Changes here apply only to newly created tickets. Existing tickets keep the deadlines computed when they were created. All deadlines use continuous UTC elapsed time (Waiting for Customer does not pause the SLA clock in Version 1).
          </p>
        </div>
      </div>

      {error && (
        <div
          role="alert"
          className="flex items-start gap-2 rounded-md border border-[#FECDCA] bg-[#FEF3F2] px-4 py-3 text-sm text-[#B42318]"
        >
          <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0" />
          <span>{error}</span>
        </div>
      )}

      {feedback && (
        <div
          role="status"
          className="flex items-start gap-2 rounded-md border border-[#ABEFC6] bg-[#ECFDF3] px-4 py-3 text-sm text-[#067647]"
        >
          <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0" />
          <span>{feedback}</span>
        </div>
      )}

      {loading && policies.length === 0 ? (
        <div className="space-y-3">
          <div className="h-28 animate-pulse rounded-lg border border-[#e4e7ec] bg-white" />
          <div className="h-28 animate-pulse rounded-lg border border-[#e4e7ec] bg-white" />
        </div>
      ) : (
        <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
          {policies.map((policy) => {
            const draft = drafts[policy.urgency];
            if (!draft) return null;
            const frNum = Number(draft.firstResponseMinutes);
            const resNum = Number(draft.resolutionMinutes);
            const isSaving = savingUrgency === policy.urgency;

            return (
              <div
                key={policy.id}
                className="rounded-lg border border-[#e4e7ec] bg-white p-5"
              >
                <div className="flex items-center justify-between gap-3">
                  <div className="flex items-center gap-2.5">
                    <UrgencyBadge urgency={policy.urgency} />
                    <span className="text-xs text-[#667085]">
                      {draft.isActive ? "Active policy" : "Disabled"}
                    </span>
                  </div>

                  <label className="inline-flex cursor-pointer items-center gap-2 text-xs font-medium text-[#344054]">
                    <input
                      type="checkbox"
                      checked={draft.isActive}
                      onChange={(e) =>
                        updateDraft(policy.urgency, {
                          isActive: e.target.checked,
                        })
                      }
                      className="h-4 w-4 rounded border-[#d0d5dd] text-[#285779] focus:ring-[#285779]"
                    />
                    <span>Active</span>
                  </label>
                </div>

                <div className="mt-4 grid grid-cols-1 gap-4 sm:grid-cols-3">
                  <div>
                    <label
                      htmlFor={`fr-${policy.urgency}`}
                      className="block text-xs font-medium text-[#344054]"
                    >
                      First Response (min)
                    </label>
                    <input
                      id={`fr-${policy.urgency}`}
                      type="number"
                      min={1}
                      max={10080}
                      value={draft.firstResponseMinutes}
                      onChange={(e) =>
                        updateDraft(policy.urgency, {
                          firstResponseMinutes: e.target.value,
                        })
                      }
                      className="mt-1 w-full rounded-md border border-[#d0d5dd] px-3 py-2 text-sm text-[#17212b] tabular-nums focus:border-[#285779] focus:outline-none focus:ring-1 focus:ring-[#285779]"
                    />
                    <p className="mt-1 text-[11px] text-[#667085]">
                      {Number.isFinite(frNum) && frNum > 0
                        ? formatMinutesCompact(frNum)
                        : "Invalid"}
                    </p>
                  </div>

                  <div>
                    <label
                      htmlFor={`res-${policy.urgency}`}
                      className="block text-xs font-medium text-[#344054]"
                    >
                      Resolution (min)
                    </label>
                    <input
                      id={`res-${policy.urgency}`}
                      type="number"
                      min={1}
                      max={43200}
                      value={draft.resolutionMinutes}
                      onChange={(e) =>
                        updateDraft(policy.urgency, {
                          resolutionMinutes: e.target.value,
                        })
                      }
                      className="mt-1 w-full rounded-md border border-[#d0d5dd] px-3 py-2 text-sm text-[#17212b] tabular-nums focus:border-[#285779] focus:outline-none focus:ring-1 focus:ring-[#285779]"
                    />
                    <p className="mt-1 text-[11px] text-[#667085]">
                      {Number.isFinite(resNum) && resNum > 0
                        ? formatMinutesCompact(resNum)
                        : "Invalid"}
                    </p>
                  </div>

                  <div>
                    <label
                      htmlFor={`warn-${policy.urgency}`}
                      className="block text-xs font-medium text-[#344054]"
                    >
                      At-Risk Warning (%)
                    </label>
                    <input
                      id={`warn-${policy.urgency}`}
                      type="number"
                      min={1}
                      max={90}
                      value={draft.warningThresholdPercent}
                      onChange={(e) =>
                        updateDraft(policy.urgency, {
                          warningThresholdPercent: e.target.value,
                        })
                      }
                      className="mt-1 w-full rounded-md border border-[#d0d5dd] px-3 py-2 text-sm text-[#17212b] tabular-nums focus:border-[#285779] focus:outline-none focus:ring-1 focus:ring-[#285779]"
                    />
                    <p className="mt-1 text-[11px] text-[#667085]">
                      Remaining time threshold
                    </p>
                  </div>
                </div>

                <div className="mt-4 flex items-center justify-end border-t border-[#e4e7ec] pt-3">
                  <button
                    type="button"
                    onClick={() => void handleSave(policy.urgency)}
                    disabled={isSaving}
                    className="inline-flex items-center gap-1.5 rounded-md bg-[#285779] px-3.5 py-2 text-xs font-medium text-white hover:bg-[#1f4661] disabled:opacity-50"
                  >
                    <Save className="h-3.5 w-3.5" />
                    <span>{isSaving ? "Saving..." : "Save Policy"}</span>
                  </button>
                </div>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}
