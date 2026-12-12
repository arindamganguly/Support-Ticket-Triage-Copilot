import { AlertOctagon, AlertTriangle, CheckCircle2, Clock, LucideIcon } from "lucide-react";
import { SLAState } from "@/lib/types";

export const SLA_STATE_LABELS: Record<SLAState, string> = {
  on_track: "On Track",
  at_risk: "At Risk",
  met: "Met",
  breached: "Breached",
};

const SLA_STATE_STYLES: Record<SLAState, { badge: string; icon: LucideIcon }> = {
  on_track: {
    badge: "border-[#C5D7E5] bg-[#EEF4F8] text-[#1F4661]",
    icon: Clock,
  },
  at_risk: {
    badge: "border-[#FEDF89] bg-[#FFFAEB] text-[#B54708]",
    icon: AlertTriangle,
  },
  met: {
    badge: "border-[#ABEFC6] bg-[#ECFDF3] text-[#067647]",
    icon: CheckCircle2,
  },
  breached: {
    badge: "border-[#FECDCA] bg-[#FEF3F2] text-[#B42318]",
    icon: AlertOctagon,
  },
};

export function SlaStatusBadge({
  state,
  labelPrefix,
  size = "md",
}: {
  state: SLAState;
  labelPrefix?: string;
  size?: "sm" | "md";
}) {
  const styles = SLA_STATE_STYLES[state];
  const Icon = styles.icon;
  const sizeClass =
    size === "sm" ? "px-2 py-0.5 text-xs" : "px-2.5 py-1 text-xs";

  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded border font-medium whitespace-nowrap ${styles.badge} ${sizeClass}`}
    >
      <Icon className="h-3 w-3 shrink-0" aria-hidden="true" />
      <span>
        {labelPrefix ? `${labelPrefix}: ` : ""}
        {SLA_STATE_LABELS[state]}
      </span>
    </span>
  );
}
