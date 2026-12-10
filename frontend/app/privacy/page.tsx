import Link from "next/link";
import { ArrowLeft, Info } from "lucide-react";

export default function PrivacyPolicyPage() {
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
          href="/terms"
          className="text-xs font-medium text-[#285779] hover:text-[#1F4661] hover:underline"
        >
          Terms and Conditions
        </Link>
      </div>

      <article className="space-y-6 rounded-lg border border-[#E4E7EC] bg-white p-6 sm:p-8">
        <header className="border-b border-[#E4E7EC] pb-5">
          <p className="text-xs font-semibold uppercase tracking-wide text-[#285779]">
            Legal and Data Handling
          </p>
          <h1 className="mt-1.5 text-2xl font-semibold tracking-tight text-[#17212B]">
            Privacy Policy
          </h1>
          <p className="mt-2 text-sm text-[#667085]">
            This document describes the data handled by the Support Ticket Triage
            Copilot application based on its current technical implementation.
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
              Bracketed placeholders below (such as legal entity, contact email,
              and retention schedule) must be completed by the project owner prior
              to production deployment.
            </p>
          </div>
        </div>

        <section className="space-y-2 text-sm leading-relaxed text-[#17212B]">
          <h2 className="text-base font-semibold text-[#17212B]">
            1. Operator Details
          </h2>
          <p className="text-[#667085]">
            Controller / Operator: <strong className="text-[#17212B]">[Insert Project Owner or Legal Entity Name]</strong>
            <br />
            Contact Email: <strong className="text-[#17212B]">[Insert Support / Privacy Contact Email]</strong>
            <br />
            Address / Jurisdiction: <strong className="text-[#17212B]">[Insert Postal Address and Governing Jurisdiction]</strong>
          </p>
        </section>

        <section className="space-y-2 text-sm leading-relaxed text-[#667085]">
          <h2 className="text-base font-semibold text-[#17212B]">
            2. Information Processed by This Application
          </h2>
          <ul className="list-disc space-y-1.5 pl-5">
            <li>
              <strong className="text-[#17212B]">Account Information:</strong>{" "}
              Full name, normalized email address, assigned role (agent or admin),
              account activation flag, verification timestamp, and an Argon2id
              cryptographic password hash. Plaintext passwords are not stored.
            </li>
            <li>
              <strong className="text-[#17212B]">Email Verification Records:</strong>{" "}
              When you register or request a verification resend, the server issues
              a 6-digit one-time verification code stored as an HMAC-SHA256 hash
              with expiration timestamps and attempt counters.
            </li>
            <li>
              <strong className="text-[#17212B]">Session and Security Cookies:</strong>{" "}
              Authenticated sessions use an HttpOnly JWT cookie (sttc_session)
              and a CSRF validation cookie (sttc_csrf). Client IP addresses may
              be held temporarily in process memory to enforce login and resend
              rate limits.
            </li>
            <li>
              <strong className="text-[#17212B]">Support Ticket Records:</strong>{" "}
              Submitted customer ticket text, predicted topic, urgency level,
              priority score, confidence estimate, summary, suggested reply draft,
              provider identifier, and timestamp are stored in PostgreSQL and
              associated with the submitting user account.
            </li>
          </ul>
        </section>

        <section className="space-y-2 text-sm leading-relaxed text-[#667085]">
          <h2 className="text-base font-semibold text-[#17212B]">
            3. External Service Transfers
          </h2>
          <p>
            Two external integrations may receive data depending on your
            deployment configuration:
          </p>
          <ul className="list-disc space-y-1.5 pl-5">
            <li>
              <strong className="text-[#17212B]">SMTP Email Provider:</strong>{" "}
              Used only to send email verification codes to your registered email
              address when SMTP credentials are configured.
            </li>
            <li>
              <strong className="text-[#17212B]">External LLM Provider:</strong>{" "}
              When an external API key (such as Google Gemini) is configured, ticket
              text submitted for analysis is sent to that provider to generate
              classifications, summaries, and draft replies. If no API key is
              configured, the backend runs a local deterministic fallback without
              calling an external model.
            </li>
          </ul>
        </section>

        <section className="space-y-2 text-sm leading-relaxed text-[#667085]">
          <h2 className="text-base font-semibold text-[#17212B]">
            4. Access Controls and Human Review
          </h2>
          <p>
            Agents can access only their own ticket history. Administrators can
            view organization ticket records and manage user roles and account
            active status. Application logs record security events such as role
            updates, account status changes, and authentication rejections.
          </p>
        </section>

        <section className="space-y-2 text-sm leading-relaxed text-[#667085]">
          <h2 className="text-base font-semibold text-[#17212B]">
            5. Retention and Your Rights
          </h2>
          <p>
            Data retention period: <strong className="text-[#17212B]">[Insert Retention Policy and Deletion Procedure]</strong>.
            To request account updates, export, or deletion, contact{" "}
            <strong className="text-[#17212B]">[Insert Privacy Contact Email]</strong>.
          </p>
        </section>
      </article>
    </div>
  );
}
