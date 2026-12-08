import Link from "next/link";
import { ArrowLeft, Info } from "lucide-react";

export default function TermsPage() {
  return (
    <div className="mx-auto max-w-3xl space-y-6 py-4">
      <div className="flex items-center justify-between gap-4">
        <Link
          href="/"
          className="inline-flex items-center gap-1.5 rounded-md border border-[#E4E7EC] bg-white px-3 py-1.5 text-xs font-medium text-[#17212B] hover:bg-[#F2F4F7] focus:outline-none focus:ring-2 focus:ring-[#285779]"
        >
          <ArrowLeft className="h-3.5 w-3.5" aria-hidden="true" />
          <span>Back to home</span>
        </Link>
        <Link
          href="/privacy"
          className="text-xs font-medium text-[#285779] hover:text-[#1F4661] hover:underline"
        >
          Privacy Policy
        </Link>
      </div>

      <article className="space-y-6 rounded-lg border border-[#E4E7EC] bg-white p-6 sm:p-8">
        <header className="border-b border-[#E4E7EC] pb-5">
          <p className="text-xs font-semibold uppercase tracking-wide text-[#285779]">
            Service Terms
          </p>
          <h1 className="mt-1.5 text-2xl font-semibold tracking-tight text-[#17212B]">
            Terms and Conditions
          </h1>
          <p className="mt-2 text-sm text-[#667085]">
            Terms governing the use of Support Ticket Triage Copilot.
          </p>
        </header>

        <div
          role="note"
          className="flex items-start gap-2.5 rounded-md border border-[#FEDF89] bg-[#FFFAEB] p-4 text-xs leading-relaxed text-[#B54708]"
        >
          <Info className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
          <div>
            <p className="font-semibold">Owner review required before public launch</p>
            <p className="mt-1">
              Legal entity details, governing law, and acceptable-use clauses
              marked in brackets must be finalized by the project owner prior to
              production launch.
            </p>
          </div>
        </div>

        <section className="space-y-2 text-sm leading-relaxed text-[#667085]">
          <h2 className="text-base font-semibold text-[#17212B]">
            1. Scope of the Application
          </h2>
          <p>
            Support Ticket Triage Copilot is an assistive customer-support triage
            workspace. It classifies submitted support ticket text, estimates
            urgency and priority, summarizes key points, and prepares an editable
            draft reply. The application does not send messages to end customers
            automatically.
          </p>
        </section>

        <section className="space-y-2 text-sm leading-relaxed text-[#667085]">
          <h2 className="text-base font-semibold text-[#17212B]">
            2. Human Review Responsibility
          </h2>
          <p>
            Suggested categories, urgency ratings, summaries, and draft replies
            are generated automatically and may contain inaccuracies or require
            account-specific context. Support agents and administrators remain
            responsible for reviewing and editing all outputs before taking
            customer action.
          </p>
        </section>

        <section className="space-y-2 text-sm leading-relaxed text-[#667085]">
          <h2 className="text-base font-semibold text-[#17212B]">
            3. Accounts, Verification, and Roles
          </h2>
          <p>
            Users must register with a valid email address and complete one-time
            passcode verification before accessing protected workspaces. Access is
            scoped by account role (Agent or Admin) and active status. Accounts
            disabled by an administrator lose access to protected routes and
            sessions.
          </p>
        </section>

        <section className="space-y-2 text-sm leading-relaxed text-[#667085]">
          <h2 className="text-base font-semibold text-[#17212B]">
            4. Acceptable Use and Ticket Data
          </h2>
          <p>
            Operators and agents should handle customer inquiries responsibly and
            avoid submitting unauthorized sensitive credentials unless covered by
            an approved deployment agreement with the external model provider.
          </p>
        </section>

        <section className="space-y-2 text-sm leading-relaxed text-[#667085]">
          <h2 className="text-base font-semibold text-[#17212B]">
            5. Governing Law and Owner Contact
          </h2>
          <p>
            Provider: <strong className="text-[#17212B]">[Insert Project Owner or Legal Entity Name]</strong>
            <br />
            Governing Jurisdiction: <strong className="text-[#17212B]">[Insert Applicable Jurisdiction]</strong>
            <br />
            Contact: <strong className="text-[#17212B]">[Insert Contact Email Address]</strong>
          </p>
        </section>
      </article>
    </div>
  );
}
