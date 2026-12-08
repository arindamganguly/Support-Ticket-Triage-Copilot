"use client";

import Link from "next/link";
import {
  ArrowRight,
  CheckSquare,
  FileText,
  History,
  Lock,
  Shield,
  SlidersHorizontal,
} from "lucide-react";
import { useAuth } from "@/components/auth/AuthProvider";

const WORKFLOW_STEPS = [
  {
    step: "Step 1",
    title: "Submit incoming ticket",
    description:
      "Paste customer message text or select from the built-in 30 synthetic sample tickets to populate the workspace.",
  },
  {
    step: "Step 2",
    title: "Review structured triage",
    description:
      "Inspect the predicted topic, urgency level, priority score from 1 to 4, confidence estimate, and human review alert.",
  },
  {
    step: "Step 3",
    title: "Edit and copy draft reply",
    description:
      "Refine the suggested response inside the reply editor before sending it manually through your customer channel.",
  },
];

const IMPLEMENTED_CAPABILITIES = [
  {
    icon: SlidersHorizontal,
    title: "Structured ticket classification",
    description:
      "Categorizes messages across six support topics and four urgency levels, with deterministic fallback when no external LLM key is configured.",
  },
  {
    icon: History,
    title: "Saved ticket history",
    description:
      "Stores every analyzed ticket in PostgreSQL scoped by account so agents can reopen prior analyses without running the model again.",
  },
  {
    icon: Lock,
    title: "Verified session access",
    description:
      "Requires email one-time verification prior to sign-in, hashes passwords with Argon2id, and secures sessions using HttpOnly cookies and CSRF tokens.",
  },
  {
    icon: Shield,
    title: "Admin and Agent roles",
    description:
      "Separates support agent triage workspaces from administrator account status controls, role assignments, and organization ticket oversight.",
  },
];

export default function LandingPage() {
  const { status, user } = useAuth();
  const isSignedIn =
    status === "authenticated" && user !== null && user.is_verified && user.is_active;
  const workspaceHref = user?.role === "admin" ? "/admin" : "/dashboard";

  return (
    <div className="space-y-12 py-2">
      <section className="rounded-lg border border-[#E4E7EC] bg-white p-6 sm:p-10">
        <div className="grid grid-cols-1 gap-8 lg:grid-cols-12 lg:items-center">
          <div className="space-y-5 lg:col-span-7">
            <p className="inline-flex items-center rounded border border-[#C5D7E5] bg-[#EEF4F8] px-2.5 py-1 text-xs font-semibold uppercase tracking-wide text-[#1F4661]">
              Support Ticket Operations
            </p>
            <h1 className="text-3xl font-semibold tracking-tight text-[#17212B] sm:text-4xl">
              Support tickets, organised from the first review.
            </h1>
            <p className="max-w-2xl text-base leading-relaxed text-[#667085]">
              Classify incoming support tickets, identify urgency, and prepare
              response drafts in one workspace. Support agents review the
              suggested response before sending it.
            </p>

            <div className="flex flex-wrap items-center gap-3 pt-1">
              {isSignedIn ? (
                <Link
                  href={workspaceHref}
                  className="inline-flex items-center gap-2 rounded-md bg-[#285779] px-5 py-2.5 text-sm font-semibold text-white hover:bg-[#1F4661] focus:outline-none focus:ring-2 focus:ring-[#285779] focus:ring-offset-2"
                >
                  <span>
                    {user?.role === "admin"
                      ? "Open Admin Dashboard"
                      : "Open Agent Workspace"}
                  </span>
                  <ArrowRight className="h-4 w-4" aria-hidden="true" />
                </Link>
              ) : (
                <>
                  <Link
                    href="/login"
                    className="inline-flex items-center gap-2 rounded-md bg-[#285779] px-5 py-2.5 text-sm font-semibold text-white hover:bg-[#1F4661] focus:outline-none focus:ring-2 focus:ring-[#285779] focus:ring-offset-2"
                  >
                    <span>Sign in</span>
                    <ArrowRight className="h-4 w-4" aria-hidden="true" />
                  </Link>
                  <Link
                    href="/register"
                    className="inline-flex items-center rounded-md border border-[#E4E7EC] bg-white px-5 py-2.5 text-sm font-semibold text-[#17212B] hover:bg-[#F2F4F7] focus:outline-none focus:ring-2 focus:ring-[#285779]"
                  >
                    Create account
                  </Link>
                </>
              )}
              <Link
                href="#workflow"
                className="inline-flex items-center rounded-md px-3 py-2 text-sm font-medium text-[#285779] hover:bg-[#EEF4F8] focus:outline-none focus:ring-2 focus:ring-[#285779]"
              >
                See how it works
              </Link>
            </div>
          </div>

          <aside
            aria-label="Workspace structure summary"
            className="rounded-lg border border-[#E4E7EC] bg-[#F7F8FA] p-5 lg:col-span-5"
          >
            <div className="flex items-center justify-between border-b border-[#E4E7EC] pb-3">
              <span className="text-xs font-semibold uppercase tracking-wide text-[#667085]">
                Assistive Triage Flow
              </span>
              <span className="rounded border border-[#C5D7E5] bg-[#EEF4F8] px-2 py-0.5 text-[11px] font-medium text-[#1F4661]">
                Human review required
              </span>
            </div>

            <div className="mt-4 space-y-3">
              <div className="rounded-md border border-[#E4E7EC] bg-white p-3.5">
                <div className="flex items-center gap-2 text-xs font-semibold text-[#17212B]">
                  <FileText
                    className="h-3.5 w-3.5 text-[#285779]"
                    aria-hidden="true"
                  />
                  <span>1. Incoming message intake</span>
                </div>
                <p className="mt-1 text-xs text-[#667085]">
                  Supports up to 10,000 characters per ticket with sample lookup.
                </p>
              </div>

              <div className="rounded-md border border-[#E4E7EC] bg-white p-3.5">
                <div className="flex items-center gap-2 text-xs font-semibold text-[#17212B]">
                  <CheckSquare
                    className="h-3.5 w-3.5 text-[#285779]"
                    aria-hidden="true"
                  />
                  <span>2. Triage fields and summary</span>
                </div>
                <p className="mt-1 text-xs text-[#667085]">
                  Outputs category, urgency, priority score, confidence, and
                  escalation flags.
                </p>
              </div>

              <div className="rounded-md border border-[#E4E7EC] bg-white p-3.5">
                <div className="flex items-center gap-2 text-xs font-semibold text-[#17212B]">
                  <Shield
                    className="h-3.5 w-3.5 text-[#285779]"
                    aria-hidden="true"
                  />
                  <span>3. Agent-controlled response</span>
                </div>
                <p className="mt-1 text-xs text-[#667085]">
                  Drafts stay editable inside the workspace and are never sent
                  without agent action.
                </p>
              </div>
            </div>
          </aside>
        </div>
      </section>

      <section id="workflow" className="space-y-4">
        <div>
          <h2 className="text-xl font-semibold tracking-tight text-[#17212B]">
            Workflow built for first-pass triage
          </h2>
          <p className="mt-1 text-sm text-[#667085]">
            A consistent three-step sequence from ticket intake to reviewed
            draft reply.
          </p>
        </div>

        <div className="grid grid-cols-1 gap-4 md:grid-cols-3">
          {WORKFLOW_STEPS.map((item) => (
            <div
              key={item.step}
              className="rounded-lg border border-[#E4E7EC] bg-white p-5"
            >
              <span className="inline-block rounded border border-[#E4E7EC] bg-[#F7F8FA] px-2 py-0.5 text-[11px] font-semibold uppercase tracking-wide text-[#285779]">
                {item.step}
              </span>
              <h3 className="mt-3 text-base font-semibold text-[#17212B]">
                {item.title}
              </h3>
              <p className="mt-1.5 text-sm leading-relaxed text-[#667085]">
                {item.description}
              </p>
            </div>
          ))}
        </div>
      </section>

      <section id="capabilities" className="space-y-4">
        <div>
          <h2 className="text-xl font-semibold tracking-tight text-[#17212B]">
            Implemented system capabilities
          </h2>
          <p className="mt-1 text-sm text-[#667085]">
            Core controls active across the frontend, API, and PostgreSQL store.
          </p>
        </div>

        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
          {IMPLEMENTED_CAPABILITIES.map((feature) => {
            const Icon = feature.icon;
            return (
              <div
                key={feature.title}
                className="flex items-start gap-3.5 rounded-lg border border-[#E4E7EC] bg-white p-5"
              >
                <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-md border border-[#C5D7E5] bg-[#EEF4F8] text-[#285779]">
                  <Icon className="h-4 w-4" aria-hidden="true" />
                </div>
                <div>
                  <h3 className="text-sm font-semibold text-[#17212B]">
                    {feature.title}
                  </h3>
                  <p className="mt-1 text-sm leading-relaxed text-[#667085]">
                    {feature.description}
                  </p>
                </div>
              </div>
            );
          })}
        </div>
      </section>
    </div>
  );
}
