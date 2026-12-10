"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import { ArrowRight, Loader2, RefreshCw, Users } from "lucide-react";
import { EmptyState, InlineAlert } from "@/components/ui/feedback";
import { ApiError, fetchAdminAgentWorkload } from "@/lib/api";
import { AgentWorkloadItem } from "@/lib/types";

export function AgentWorkloadTable({
  compact = false,
}: {
  compact?: boolean;
}) {
  const [items, setItems] = useState<AgentWorkloadItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadWorkload = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await fetchAdminAgentWorkload();
      setItems(res.items);
    } catch (err) {
      setError(
        err instanceof ApiError
          ? err.message
          : "Failed to load agent workload counts."
      );
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadWorkload();
  }, [loadWorkload]);

  return (
    <div className="space-y-4">
      {!compact && (
        <div className="flex flex-wrap items-center justify-between gap-4 rounded-lg border border-[#E4E7EC] bg-white px-5 py-4">
          <div>
            <h1 className="text-xl font-semibold tracking-tight text-[#17212B]">
              Agent Workload
            </h1>
            <p className="mt-1 text-sm text-[#667085]">
              Active assigned ticket counts calculated from PostgreSQL across
              verified active Agents (excluding resolved and closed tickets).
            </p>
          </div>

          <button
            type="button"
            onClick={() => void loadWorkload()}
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
      )}

      {error && (
        <InlineAlert
          variant="error"
          message={error}
          action={
            <button
              type="button"
              onClick={() => void loadWorkload()}
              className="rounded-md border border-[#FECDCA] bg-white px-3 py-1 text-xs font-semibold text-[#B42318] hover:bg-[#FEF3F2]"
            >
              Retry
            </button>
          }
        />
      )}

      {loading && items.length === 0 && !error ? (
        <div className="flex min-h-[160px] items-center justify-center rounded-lg border border-[#E4E7EC] bg-white p-6">
          <div className="text-center">
            <Loader2
              className="mx-auto h-5 w-5 animate-spin text-[#285779]"
              aria-hidden="true"
            />
            <p className="mt-2 text-xs text-[#667085]">
              Calculating agent workload...
            </p>
          </div>
        </div>
      ) : !error && items.length === 0 ? (
        <EmptyState
          icon={Users}
          title="No active verified agents found"
          description="Active verified accounts with the agent role appear here once registered and verified."
        />
      ) : (
        <div className="overflow-hidden rounded-lg border border-[#E4E7EC] bg-white">
          {compact && (
            <div className="flex items-center justify-between border-b border-[#E4E7EC] px-5 py-3">
              <div>
                <h2 className="text-sm font-semibold text-[#17212B]">
                  Active Agent Workload
                </h2>
                <p className="text-xs text-[#667085]">
                  Open, in-progress, and pending tickets per active Agent.
                </p>
              </div>
              <Link
                href="/admin/agents"
                className="text-xs font-semibold text-[#285779] hover:text-[#1F4661] hover:underline"
              >
                Full workload view
              </Link>
            </div>
          )}

          <div className="overflow-x-auto">
            <table className="min-w-full divide-y divide-[#E4E7EC] text-left text-sm">
              <thead className="bg-[#F7F8FA] text-xs font-semibold uppercase tracking-wide text-[#667085]">
                <tr>
                  <th className="px-5 py-3">Agent</th>
                  <th className="px-4 py-3 text-right">Active Workload</th>
                  <th className="px-4 py-3 text-right">Open</th>
                  <th className="px-4 py-3 text-right">In Progress</th>
                  <th className="px-4 py-3 text-right">Waiting for Customer</th>
                  <th className="px-4 py-3 text-right">Total Assigned</th>
                  <th className="px-5 py-3 text-right">Queue</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#E4E7EC] bg-white">
                {items.map((agent) => (
                  <tr key={agent.agent_id} className="hover:bg-[#F7F8FA]">
                    <td className="px-5 py-3.5">
                      <p className="font-semibold text-[#17212B]">
                        {agent.name}
                      </p>
                      <p className="text-xs text-[#667085]">{agent.email}</p>
                    </td>
                    <td className="px-4 py-3.5 text-right font-semibold tabular-nums text-[#17212B]">
                      {agent.active_ticket_count}
                    </td>
                    <td className="px-4 py-3.5 text-right text-xs tabular-nums text-[#667085]">
                      {agent.open_count}
                    </td>
                    <td className="px-4 py-3.5 text-right text-xs tabular-nums text-[#667085]">
                      {agent.in_progress_count}
                    </td>
                    <td className="px-4 py-3.5 text-right text-xs tabular-nums text-[#667085]">
                      {agent.waiting_for_customer_count}
                    </td>
                    <td className="px-4 py-3.5 text-right text-xs tabular-nums text-[#667085]">
                      {agent.total_assigned_count}
                    </td>
                    <td className="whitespace-nowrap px-5 py-3.5 text-right">
                      <Link
                        href={`/admin/tickets?assigned_to_id=${encodeURIComponent(agent.agent_id)}`}
                        className="inline-flex items-center gap-1 rounded-md border border-[#E4E7EC] bg-white px-2.5 py-1 text-xs font-semibold text-[#17212B] hover:bg-[#F2F4F7] focus:outline-none focus:ring-2 focus:ring-[#285779]"
                      >
                        <span>View queue</span>
                        <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
                      </Link>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  );
}
