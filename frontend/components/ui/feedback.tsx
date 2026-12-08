import { AlertCircle, CheckCircle2, Info, LucideIcon } from "lucide-react";

type AlertVariant = "error" | "success" | "info" | "warning";

const ALERT_STYLES: Record<
  AlertVariant,
  { container: string; icon: LucideIcon; iconColor: string }
> = {
  error: {
    container: "border-[#FECDCA] bg-[#FEF3F2] text-[#B42318]",
    icon: AlertCircle,
    iconColor: "text-[#B42318]",
  },
  success: {
    container: "border-[#ABEFC6] bg-[#ECFDF3] text-[#067647]",
    icon: CheckCircle2,
    iconColor: "text-[#067647]",
  },
  warning: {
    container: "border-[#FEDF89] bg-[#FFFAEB] text-[#B54708]",
    icon: AlertCircle,
    iconColor: "text-[#B54708]",
  },
  info: {
    container: "border-[#C5D7E5] bg-[#EEF4F8] text-[#17212B]",
    icon: Info,
    iconColor: "text-[#285779]",
  },
};

export function InlineAlert({
  variant = "info",
  title,
  message,
  action,
  role,
}: {
  variant?: AlertVariant;
  title?: string;
  message: string;
  action?: React.ReactNode;
  role?: "alert" | "status";
}) {
  const style = ALERT_STYLES[variant];
  const Icon = style.icon;
  const resolvedRole = role ?? (variant === "error" ? "alert" : "status");

  return (
    <div
      role={resolvedRole}
      className={`flex flex-wrap items-start justify-between gap-3 rounded-lg border px-4 py-3 text-sm ${style.container}`}
    >
      <div className="flex items-start gap-2.5">
        <Icon
          className={`mt-0.5 h-4 w-4 shrink-0 ${style.iconColor}`}
          aria-hidden="true"
        />
        <div>
          {title && <p className="font-semibold">{title}</p>}
          <p className={title ? "mt-0.5 text-xs leading-relaxed" : "text-xs leading-relaxed"}>
            {message}
          </p>
        </div>
      </div>
      {action && <div className="shrink-0">{action}</div>}
    </div>
  );
}

export function EmptyState({
  icon: Icon,
  title,
  description,
  actions,
}: {
  icon: LucideIcon;
  title: string;
  description: string;
  actions?: React.ReactNode;
}) {
  return (
    <section className="rounded-lg border border-dashed border-[#D0D5DD] bg-white px-6 py-10 text-center">
      <div className="mx-auto flex h-10 w-10 items-center justify-center rounded-md border border-[#E4E7EC] bg-[#F7F8FA] text-[#285779]">
        <Icon className="h-5 w-5" aria-hidden="true" />
      </div>
      <h2 className="mt-4 text-base font-semibold text-[#17212B]">{title}</h2>
      <p className="mx-auto mt-1.5 max-w-md text-sm leading-relaxed text-[#667085]">
        {description}
      </p>
      {actions && (
        <div className="mt-5 flex flex-wrap items-center justify-center gap-3">
          {actions}
        </div>
      )}
    </section>
  );
}
