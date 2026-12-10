import {
  AlertOctagon,
  AlertTriangle,
  CheckCircle2,
  Clock,
  FolderClosed,
  Loader2,
  LucideIcon,
  Minus,
  PauseCircle,
} from "lucide-react";
import {
  STATUS_LABELS,
  TOPIC_LABELS,
  TicketStatus,
  TicketTopic,
  TicketUrgency,
  URGENCY_LABELS,
} from "@/lib/types";

const URGENCY_STYLES: Record<
  TicketUrgency,
  { badge: string; icon: LucideIcon }
> = {
  critical: {
    badge: "border-[#FECDCA] bg-[#FEF3F2] text-[#B42318]",
    icon: AlertOctagon,
  },
  high: {
    badge: "border-[#FEDF89] bg-[#FFFAEB] text-[#B54708]",
    icon: AlertTriangle,
  },
  medium: {
    badge: "border-[#C5D7E5] bg-[#EEF4F8] text-[#1F4661]",
    icon: Clock,
  },
  low: {
    badge: "border-[#E4E7EC] bg-[#F2F4F7] text-[#475467]",
    icon: Minus,
  },
};

const STATUS_STYLES: Record<
  TicketStatus,
  { badge: string; icon: LucideIcon }
> = {
  open: {
    badge: "border-[#C5D7E5] bg-[#EEF4F8] text-[#1F4661]",
    icon: Clock,
  },
  in_progress: {
    badge: "border-[#C5D7E5] bg-[#FFFFFF] text-[#285779]",
    icon: Loader2,
  },
  waiting_for_customer: {
    badge: "border-[#FEDF89] bg-[#FFFAEB] text-[#B54708]",
    icon: PauseCircle,
  },
  resolved: {
    badge: "border-[#ABEFC6] bg-[#ECFDF3] text-[#067647]",
    icon: CheckCircle2,
  },
  closed: {
    badge: "border-[#E4E7EC] bg-[#F2F4F7] text-[#667085]",
    icon: FolderClosed,
  },
};

export function UrgencyBadge({
  urgency,
  size = "md",
}: {
  urgency: TicketUrgency;
  size?: "sm" | "md";
}) {
  const styles = URGENCY_STYLES[urgency];
  const Icon = styles.icon;
  const sizeClass =
    size === "sm" ? "px-2 py-0.5 text-xs" : "px-2.5 py-1 text-xs";

  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded border font-medium ${styles.badge} ${sizeClass}`}
    >
      <Icon className="h-3 w-3 shrink-0" aria-hidden="true" />
      <span>{URGENCY_LABELS[urgency]}</span>
    </span>
  );
}

export function TopicBadge({
  topic,
  size = "md",
}: {
  topic: TicketTopic;
  size?: "sm" | "md";
}) {
  const sizeClass =
    size === "sm" ? "px-2 py-0.5 text-xs" : "px-2.5 py-1 text-xs";

  return (
    <span
      className={`inline-flex items-center rounded border border-[#C5D7E5] bg-[#EEF4F8] font-medium text-[#1F4661] ${sizeClass}`}
    >
      {TOPIC_LABELS[topic]}
    </span>
  );
}

export function StatusBadge({
  status,
  size = "md",
}: {
  status: TicketStatus;
  size?: "sm" | "md";
}) {
  const styles = STATUS_STYLES[status];
  const Icon = styles.icon;
  const sizeClass =
    size === "sm" ? "px-2 py-0.5 text-xs" : "px-2.5 py-1 text-xs";

  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded border font-medium ${styles.badge} ${sizeClass}`}
    >
      <Icon className="h-3 w-3 shrink-0" aria-hidden="true" />
      <span>{STATUS_LABELS[status]}</span>
    </span>
  );
}
