import {
  TOPIC_LABELS,
  TicketTopic,
  TicketUrgency,
  URGENCY_LABELS,
} from "@/lib/types";

const URGENCY_STYLES: Record<
  TicketUrgency,
  { badge: string; dot: string }
> = {
  critical: {
    badge: "border-rose-200 bg-rose-50 text-rose-800",
    dot: "bg-rose-600",
  },
  high: {
    badge: "border-amber-200 bg-amber-50 text-amber-800",
    dot: "bg-amber-600",
  },
  medium: {
    badge: "border-sky-200 bg-sky-50 text-sky-800",
    dot: "bg-sky-600",
  },
  low: {
    badge: "border-slate-200 bg-slate-100 text-slate-700",
    dot: "bg-slate-500",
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
  const sizeClass =
    size === "sm" ? "px-2 py-0.5 text-xs" : "px-2.5 py-1 text-xs";

  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-full border font-medium ${styles.badge} ${sizeClass}`}
    >
      <span
        className={`h-1.5 w-1.5 rounded-full ${styles.dot}`}
        aria-hidden="true"
      />
      {URGENCY_LABELS[urgency]}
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
      className={`inline-flex items-center rounded-full border border-indigo-200 bg-indigo-50 font-medium text-indigo-800 ${sizeClass}`}
    >
      {TOPIC_LABELS[topic]}
    </span>
  );
}
