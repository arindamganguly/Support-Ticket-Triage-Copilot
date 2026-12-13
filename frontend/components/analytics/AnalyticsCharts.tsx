"use client";

import { useState } from "react";
import { BarChart3, Clock, ShieldAlert } from "lucide-react";
import {
  SLAPerformanceResponse,
  TicketTrendsResponse,
  TrendBucketItem,
} from "@/lib/types";
import { formatComplianceRate } from "./analytics-utils";

export function AnalyticsChartSkeleton({ heightClass = "h-56" }: { heightClass?: string }) {
  return (
    <div
      aria-busy="true"
      className={`animate-pulse rounded-md border border-[#E4E7EC] bg-[#F7F8FA] p-4 ${heightClass}`}
    >
      <div className="h-3 w-36 rounded bg-[#E4E7EC]" />
      <div className="mt-4 space-y-3">
        <div className="h-4 w-full rounded bg-[#E4E7EC]" />
        <div className="h-4 w-5/6 rounded bg-[#E4E7EC]" />
        <div className="h-4 w-2/3 rounded bg-[#E4E7EC]" />
        <div className="h-4 w-1/2 rounded bg-[#E4E7EC]" />
      </div>
    </div>
  );
}

export function ChartEmptyState({
  title,
  description,
}: {
  title: string;
  description: string;
}) {
  return (
    <div className="flex min-h-[180px] flex-col items-center justify-center rounded-md border border-dashed border-[#D0D5DD] bg-[#F7F8FA]/60 px-4 py-8 text-center">
      <BarChart3 className="h-6 w-6 text-[#667085]" aria-hidden="true" />
      <p className="mt-2 text-sm font-semibold text-[#17212B]">{title}</p>
      <p className="mt-1 max-w-sm text-xs text-[#667085]">{description}</p>
    </div>
  );
}

export function TicketVolumeTrendChart({
  data,
  loading,
}: {
  data: TicketTrendsResponse | null;
  loading: boolean;
}) {
  const [hoveredBucket, setHoveredBucket] = useState<TrendBucketItem | null>(
    null
  );

  const hasData =
    data !== null &&
    (data.total_created > 0 ||
      data.total_resolved > 0 ||
      data.total_breached > 0);

  const maxCount = data
    ? Math.max(
        1,
        ...data.series.map((b) =>
          Math.max(b.created_count, b.resolved_count, b.breached_count)
        )
      )
    : 1;

  const activePoint =
    hoveredBucket ?? (data && data.series.length > 0 ? data.series[data.series.length - 1] : null);

  return (
    <section className="rounded-lg border border-[#E4E7EC] bg-white p-5">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h2 className="text-sm font-semibold text-[#17212B]">
            Ticket Volume &amp; SLA Breaches Over Time
          </h2>
          <p className="mt-0.5 text-xs text-[#667085]">
            {data
              ? `Grouped by ${data.period.group_by} (${data.period.start_date} to ${data.period.end_date} UTC)`
              : "Created tickets, qualifying resolutions, and breached SLAs per period bucket"}
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-3 text-xs">
          <span className="inline-flex items-center gap-1.5 font-medium text-[#17212B]">
            <span className="h-2.5 w-2.5 rounded-xs bg-[#285779]" aria-hidden="true" />
            <span>Created ({data?.total_created ?? 0})</span>
          </span>
          <span className="inline-flex items-center gap-1.5 font-medium text-[#17212B]">
            <span className="h-2.5 w-2.5 rounded-xs bg-[#067647]" aria-hidden="true" />
            <span>Resolved ({data?.total_resolved ?? 0})</span>
          </span>
          <span className="inline-flex items-center gap-1.5 font-medium text-[#17212B]">
            <span className="h-2.5 w-2.5 rounded-xs bg-[#B42318]" aria-hidden="true" />
            <span>Breached ({data?.total_breached ?? 0})</span>
          </span>
        </div>
      </div>

      <div className="mt-4">
        {loading && !data ? (
          <AnalyticsChartSkeleton heightClass="h-60" />
        ) : !data || !hasData ? (
          <ChartEmptyState
            title="No ticket activity in this period"
            description="Adjust the date range or filters to inspect ticket volume and resolution trends."
          />
        ) : (
          <div className="space-y-3">
            {activePoint && (
              <div className="flex flex-wrap items-center justify-between gap-2 rounded-md border border-[#E4E7EC] bg-[#F7F8FA] px-3 py-2 text-xs">
                <span className="font-semibold text-[#17212B]">
                  {hoveredBucket ? `Selected: ${activePoint.label}` : `Latest: ${activePoint.label}`}{" "}
                  <span className="font-normal text-[#667085]">
                    ({activePoint.bucket})
                  </span>
                </span>
                <div className="flex flex-wrap items-center gap-3 tabular-nums">
                  <span className="text-[#1F4661]">
                    Created: <strong>{activePoint.created_count}</strong>
                  </span>
                  <span className="text-[#067647]">
                    Resolved: <strong>{activePoint.resolved_count}</strong>
                  </span>
                  <span className="text-[#B42318]">
                    SLA Breached: <strong>{activePoint.breached_count}</strong>
                  </span>
                </div>
              </div>
            )}

            <div className="overflow-x-auto pb-1">
              <div
                className="flex h-48 min-w-[420px] items-end gap-1.5 border-b border-l border-[#E4E7EC] px-2 pt-4"
                role="list"
                aria-label="Ticket volume time series"
              >
                {data.series.map((item) => {
                  const createdPct = Math.round((item.created_count / maxCount) * 100);
                  const resolvedPct = Math.round((item.resolved_count / maxCount) * 100);
                  const breachedPct = Math.round((item.breached_count / maxCount) * 100);
                  const showLabel =
                    data.series.length <= 14 ||
                    data.series.indexOf(item) %
                      Math.ceil(data.series.length / 10) ===
                      0;

                  return (
                    <button
                      key={item.bucket}
                      type="button"
                      role="listitem"
                      onMouseEnter={() => setHoveredBucket(item)}
                      onFocus={() => setHoveredBucket(item)}
                      aria-label={`${item.label}: ${item.created_count} created, ${item.resolved_count} resolved, ${item.breached_count} breached`}
                      className="group flex h-full flex-1 flex-col items-center justify-end rounded px-0.5 focus:bg-[#EEF4F8] focus:outline-none focus:ring-2 focus:ring-[#285779]"
                    >
                      <div className="flex h-full w-full items-end justify-center gap-0.5">
                        <div
                          className="w-2 max-w-[12px] rounded-t-xs bg-[#285779] transition-all group-hover:bg-[#1F4661]"
                          style={{
                            height: item.created_count > 0 ? `${Math.max(6, createdPct)}%` : "2px",
                            opacity: item.created_count > 0 ? 1 : 0.15,
                          }}
                        />
                        <div
                          className="w-2 max-w-[12px] rounded-t-xs bg-[#067647] transition-all"
                          style={{
                            height: item.resolved_count > 0 ? `${Math.max(6, resolvedPct)}%` : "2px",
                            opacity: item.resolved_count > 0 ? 1 : 0.15,
                          }}
                        />
                        {item.breached_count > 0 && (
                          <div
                            className="w-1.5 max-w-[8px] rounded-t-xs bg-[#B42318]"
                            style={{
                              height: `${Math.max(6, breachedPct)}%`,
                            }}
                          />
                        )}
                      </div>
                      <span className="mt-1.5 h-4 whitespace-nowrap text-[10px] text-[#667085]">
                        {showLabel ? item.label : ""}
                      </span>
                    </button>
                  );
                })}
              </div>
            </div>
          </div>
        )}
      </div>
    </section>
  );
}

export interface HorizontalBarItem {
  key: string;
  label: string;
  count: number;
  percentage?: number;
  barColorClass?: string;
  badgeText?: string;
}

export function HorizontalDistributionCard({
  title,
  subtitle,
  items,
  total,
  loading,
  emptyTitle,
  emptyDescription,
  unitLabel = "tickets",
}: {
  title: string;
  subtitle: string;
  items: HorizontalBarItem[];
  total: number;
  loading: boolean;
  emptyTitle: string;
  emptyDescription: string;
  unitLabel?: string;
}) {
  const maxCount = Math.max(1, ...items.map((item) => item.count));

  return (
    <section className="rounded-lg border border-[#E4E7EC] bg-white p-5">
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div>
          <h2 className="text-sm font-semibold text-[#17212B]">{title}</h2>
          <p className="mt-0.5 text-xs text-[#667085]">{subtitle}</p>
        </div>
        <span className="rounded border border-[#E4E7EC] bg-[#F7F8FA] px-2 py-0.5 text-xs font-semibold tabular-nums text-[#17212B]">
          {total} {unitLabel}
        </span>
      </div>

      <div className="mt-4">
        {loading && items.length === 0 ? (
          <AnalyticsChartSkeleton />
        ) : items.length === 0 || total === 0 ? (
          <ChartEmptyState title={emptyTitle} description={emptyDescription} />
        ) : (
          <ul className="space-y-3">
            {items.map((item) => {
              const widthPct =
                item.count > 0 ? Math.max(3, Math.round((item.count / maxCount) * 100)) : 0;
              return (
                <li key={item.key} className="space-y-1">
                  <div className="flex items-center justify-between gap-2 text-xs">
                    <div className="flex min-w-0 items-center gap-2">
                      <span className="truncate font-medium text-[#17212B]">
                        {item.label}
                      </span>
                      {item.badgeText && (
                        <span className="rounded border border-[#E4E7EC] bg-[#F7F8FA] px-1.5 py-0.5 text-[10px] font-semibold text-[#475467]">
                          {item.badgeText}
                        </span>
                      )}
                    </div>
                    <span className="shrink-0 tabular-nums font-semibold text-[#17212B]">
                      {item.count}
                      {item.percentage !== undefined ? (
                        <span className="ml-1 font-normal text-[#667085]">
                          ({item.percentage.toFixed(1)}%)
                        </span>
                      ) : null}
                    </span>
                  </div>
                  <div
                    className="h-2.5 w-full overflow-hidden rounded-full bg-[#F2F4F7]"
                    role="progressbar"
                    aria-valuenow={item.count}
                    aria-valuemin={0}
                    aria-valuemax={maxCount}
                    aria-label={`${item.label}: ${item.count}`}
                  >
                    <div
                      className={`h-full rounded-full ${item.barColorClass ?? "bg-[#285779]"}`}
                      style={{ width: `${widthPct}%` }}
                    />
                  </div>
                </li>
              );
            })}
          </ul>
        )}
      </div>
    </section>
  );
}

export function SlaOutcomesCard({
  data,
  loading,
}: {
  data: SLAPerformanceResponse | null;
  loading: boolean;
}) {
  return (
    <section className="rounded-lg border border-[#E4E7EC] bg-white p-5">
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div>
          <h2 className="text-sm font-semibold text-[#17212B]">
            SLA Compliance &amp; Outcomes
          </h2>
          <p className="mt-0.5 text-xs text-[#667085]">
            Met, breached, and not-measurable outcomes (pending or missing SLA targets)
          </p>
        </div>
        {data && (
          <span className="inline-flex items-center gap-1 rounded border border-[#C5D7E5] bg-[#EEF4F8] px-2.5 py-0.5 text-xs font-semibold tabular-nums text-[#1F4661]">
            Compliance: {formatComplianceRate(data.compliance_rate)}
          </span>
        )}
      </div>

      <div className="mt-4">
        {loading && !data ? (
          <AnalyticsChartSkeleton heightClass="h-64" />
        ) : !data || data.total_tickets === 0 ? (
          <ChartEmptyState
            title="No SLA records in this period"
            description="No tickets match the selected period and filters to evaluate SLA compliance."
          />
        ) : (
          <div className="space-y-4">
            <div className="grid grid-cols-1 gap-2.5 sm:grid-cols-3">
              <div className="rounded-md border border-[#ABEFC6] bg-[#ECFDF3] px-3 py-2.5">
                <p className="text-[11px] font-semibold uppercase tracking-wide text-[#067647]">
                  SLA Met
                </p>
                <p className="mt-1 text-xl font-semibold tabular-nums text-[#17212B]">
                  {data.met_count}
                </p>
                <p className="text-[11px] text-[#475467]">
                  Out of {data.eligible_count} measurable
                </p>
              </div>
              <div className="rounded-md border border-[#FECDCA] bg-[#FEF3F2] px-3 py-2.5">
                <p className="text-[11px] font-semibold uppercase tracking-wide text-[#B42318]">
                  SLA Breached
                </p>
                <p className="mt-1 text-xl font-semibold tabular-nums text-[#17212B]">
                  {data.breached_count}
                </p>
                <p className="text-[11px] text-[#475467]">
                  Missed response or resolution
                </p>
              </div>
              <div className="rounded-md border border-[#E4E7EC] bg-[#F7F8FA] px-3 py-2.5">
                <p className="text-[11px] font-semibold uppercase tracking-wide text-[#475467]">
                  Not Measurable
                </p>
                <p className="mt-1 text-xl font-semibold tabular-nums text-[#17212B]">
                  {data.not_measurable_count}
                </p>
                <p className="text-[11px] text-[#667085]">
                  {data.in_progress_count} in-flight, {data.missing_or_invalid_count} missing SLA
                </p>
              </div>
            </div>

            <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
              <TargetMiniSummary
                title="First Response Target"
                icon={<Clock className="h-3.5 w-3.5 text-[#285779]" aria-hidden="true" />}
                met={data.first_response.met}
                breached={data.first_response.breached}
                atRisk={data.first_response.at_risk}
                onTrack={data.first_response.on_track}
                missing={data.first_response.missing}
              />
              <TargetMiniSummary
                title="Resolution Target"
                icon={<ShieldAlert className="h-3.5 w-3.5 text-[#285779]" aria-hidden="true" />}
                met={data.resolution.met}
                breached={data.resolution.breached}
                atRisk={data.resolution.at_risk}
                onTrack={data.resolution.on_track}
                missing={data.resolution.missing}
              />
            </div>

            {data.by_urgency.length > 0 && (
              <div className="overflow-x-auto rounded-md border border-[#E4E7EC]">
                <table className="min-w-full divide-y divide-[#E4E7EC] text-left text-xs">
                  <thead className="bg-[#F7F8FA] font-semibold uppercase tracking-wide text-[#667085]">
                    <tr>
                      <th className="px-3 py-2">Urgency</th>
                      <th className="px-3 py-2 text-right">Total</th>
                      <th className="px-3 py-2 text-right">Met</th>
                      <th className="px-3 py-2 text-right">Breached</th>
                      <th className="px-3 py-2 text-right">In-Flight / N/A</th>
                      <th className="px-3 py-2 text-right">Compliance</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-[#E4E7EC] bg-white">
                    {data.by_urgency.map((row) => (
                      <tr key={row.urgency}>
                        <td className="px-3 py-2 font-medium text-[#17212B]">
                          {row.label}
                        </td>
                        <td className="px-3 py-2 text-right tabular-nums text-[#475467]">
                          {row.total}
                        </td>
                        <td className="px-3 py-2 text-right tabular-nums font-medium text-[#067647]">
                          {row.met}
                        </td>
                        <td className="px-3 py-2 text-right tabular-nums font-medium text-[#B42318]">
                          {row.breached}
                        </td>
                        <td className="px-3 py-2 text-right tabular-nums text-[#667085]">
                          {row.not_measurable}
                        </td>
                        <td className="px-3 py-2 text-right tabular-nums font-semibold text-[#17212B]">
                          {formatComplianceRate(row.compliance_rate)}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>
        )}
      </div>
    </section>
  );
}

function TargetMiniSummary({
  title,
  icon,
  met,
  breached,
  atRisk,
  onTrack,
  missing,
}: {
  title: string;
  icon: React.ReactNode;
  met: number;
  breached: number;
  atRisk: number;
  onTrack: number;
  missing: number;
}) {
  return (
    <div className="rounded-md border border-[#E4E7EC] bg-[#F7F8FA]/60 p-3">
      <div className="flex items-center gap-1.5 text-xs font-semibold text-[#17212B]">
        {icon}
        <span>{title}</span>
      </div>
      <dl className="mt-2 grid grid-cols-5 gap-1 text-center text-[11px]">
        <div>
          <dt className="text-[#667085]">Met</dt>
          <dd className="font-semibold tabular-nums text-[#067647]">{met}</dd>
        </div>
        <div>
          <dt className="text-[#667085]">Breach</dt>
          <dd className="font-semibold tabular-nums text-[#B42318]">{breached}</dd>
        </div>
        <div>
          <dt className="text-[#667085]">Risk</dt>
          <dd className="font-semibold tabular-nums text-[#B54708]">{atRisk}</dd>
        </div>
        <div>
          <dt className="text-[#667085]">Track</dt>
          <dd className="font-semibold tabular-nums text-[#1F4661]">{onTrack}</dd>
        </div>
        <div>
          <dt className="text-[#667085]">Missing</dt>
          <dd className="font-semibold tabular-nums text-[#475467]">{missing}</dd>
        </div>
      </dl>
    </div>
  );
}
