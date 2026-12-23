import type { Metadata } from "next";
import Link from "next/link";
import { ArrowLeft, Info } from "lucide-react";
import { PrintPolicyButton } from "@/components/legal/PrintPolicyButton";

export const metadata: Metadata = {
  title: "Privacy Policy | Support Ticket Triage Copilot",
  description:
    "Privacy Policy describing personal data collection, OTP verification, session cookies, AI ticket triage processing, retention, security controls, and user rights in Support Ticket Triage Copilot.",
};

const POLICY_SECTIONS = [
  { id: "introduction", number: "1", title: "Introduction" },
  { id: "information-we-collect", number: "2", title: "Information We Collect" },
  {
    id: "automatically-collected-information",
    number: "3",
    title: "Automatically Collected Information",
  },
  {
    id: "cookies-and-sessions",
    number: "4",
    title: "Cookies and Session Management",
  },
  {
    id: "how-we-use-information",
    number: "5",
    title: "How We Use Your Information",
  },
  {
    id: "ai-processing",
    number: "6",
    title: "AI Processing and Third-Party AI Services",
  },
  { id: "data-retention", number: "7", title: "Data Retention" },
  {
    id: "sharing-of-information",
    number: "8",
    title: "Sharing of Personal Information",
  },
  { id: "data-security", number: "9", title: "Data Security" },
  {
    id: "user-rights-and-requests",
    number: "10",
    title: "User Rights and Privacy Requests",
  },
  {
    id: "third-party-services",
    number: "11",
    title: "Third-Party Websites and Services",
  },
  { id: "childrens-privacy", number: "12", title: "Children's Privacy" },
  { id: "changes-to-policy", number: "13", title: "Changes to This Privacy Policy" },
  { id: "contact-information", number: "14", title: "Contact Information" },
] as const;

const EFFECTIVE_DATE = "[TODO: Insert Effective Date, e.g., DD Month YYYY]";
const LAST_UPDATED_DATE = "14 December 2026";

export default function PrivacyPolicyPage() {
  return (
    <div className="mx-auto max-w-6xl space-y-6 py-2">
      <div className="flex flex-wrap items-center justify-between gap-3 print:hidden">
        <Link
          href="/"
          className="inline-flex items-center gap-1.5 rounded-md border border-[#E4E7EC] bg-white px-3 py-1.5 text-xs font-medium text-[#17212B] hover:bg-[#F2F4F7] focus:outline-none focus:ring-2 focus:ring-[#285779]"
        >
          <ArrowLeft className="h-3.5 w-3.5" aria-hidden="true" />
          <span>Back to home</span>
        </Link>

        <div className="flex flex-wrap items-center gap-3">
          <PrintPolicyButton />
          <Link
            href="/terms"
            className="rounded text-xs font-semibold text-[#285779] hover:text-[#1F4661] hover:underline focus:outline-none focus:ring-2 focus:ring-[#285779]"
          >
            Terms and Conditions
          </Link>
        </div>
      </div>

      <div className="grid grid-cols-1 gap-8 lg:grid-cols-12 lg:items-start">
        <aside
          aria-label="Table of contents"
          className="rounded-lg border border-[#E4E7EC] bg-white p-5 lg:sticky lg:top-24 lg:col-span-4 print:hidden"
        >
          <p className="text-[11px] font-semibold uppercase tracking-wider text-[#667085]">
            On this page
          </p>
          <nav aria-label="Privacy policy sections" className="mt-3">
            <ol className="space-y-1.5 text-xs">
              {POLICY_SECTIONS.map((section) => (
                <li key={section.id}>
                  <a
                    href={`#${section.id}`}
                    className="flex items-baseline gap-2 rounded px-2 py-1 text-[#475467] transition-colors hover:bg-[#F7F8FA] hover:text-[#1F4661] focus:outline-none focus:ring-2 focus:ring-[#285779]"
                  >
                    <span className="w-5 shrink-0 font-mono text-[11px] font-semibold text-[#285779]">
                      {section.number}.
                    </span>
                    <span>{section.title}</span>
                  </a>
                </li>
              ))}
            </ol>
          </nav>

          <div className="mt-5 border-t border-[#E4E7EC] pt-4 text-[11px] leading-relaxed text-[#667085]">
            <p className="font-semibold text-[#17212B]">Related documentation</p>
            <div className="mt-1.5 flex flex-wrap gap-3">
              <Link
                href="/terms"
                className="font-medium text-[#285779] hover:text-[#1F4661] hover:underline"
              >
                Terms &amp; Conditions
              </Link>
              <Link
                href="/register"
                className="font-medium text-[#285779] hover:text-[#1F4661] hover:underline"
              >
                Registration
              </Link>
              <Link
                href="/login"
                className="font-medium text-[#285779] hover:text-[#1F4661] hover:underline"
              >
                Sign in
              </Link>
            </div>
          </div>
        </aside>

        <article className="rounded-lg border border-[#E4E7EC] bg-white p-6 sm:p-10 lg:col-span-8 print:border-0 print:p-0">
          <header className="border-b border-[#E4E7EC] pb-6">
            <p className="text-xs font-semibold uppercase tracking-wider text-[#285779]">
              Legal &amp; Data Protection Documentation
            </p>
            <h1 className="mt-2 text-2xl font-semibold tracking-tight text-[#17212B] sm:text-3xl">
              Privacy Policy
            </h1>
            <p className="mt-2.5 max-w-2xl text-sm leading-relaxed text-[#475467]">
              This Privacy Policy describes how{" "}
              <strong className="font-semibold text-[#17212B]">
                Support Ticket Triage Copilot
              </strong>{" "}
              (&ldquo;the Application&rdquo;), operated by{" "}
              <strong className="font-semibold text-[#17212B]">
                [TODO: Insert Organisation / Project Owner Legal Name]
              </strong>
              , collects, uses, processes, stores, shares, and protects personal
              information based on the Application&apos;s actual technical
              architecture.
            </p>

            <dl className="mt-4 flex flex-wrap gap-x-6 gap-y-2 rounded-md border border-[#E4E7EC] bg-[#F7F8FA] px-4 py-3 text-xs">
              <div>
                <dt className="inline font-medium text-[#667085]">Last updated: </dt>
                <dd className="inline font-semibold text-[#17212B]">
                  {LAST_UPDATED_DATE}
                </dd>
              </div>
              <div>
                <dt className="inline font-medium text-[#667085]">Effective date: </dt>
                <dd className="inline font-semibold text-[#17212B]">
                  {EFFECTIVE_DATE}
                </dd>
              </div>
            </dl>
          </header>

          <div
            role="note"
            className="mt-6 flex items-start gap-2.5 rounded-md border border-[#FEDF89] bg-[#FFFAEB] p-4 text-xs leading-relaxed text-[#B54708] print:border-[#E4E7EC] print:bg-white print:text-[#17212B]"
          >
            <Info className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
            <div>
              <p className="font-semibold">
                Pre-production legal review and owner configuration required
              </p>
              <p className="mt-1">
                Publishing a Privacy Policy alone does not establish legal
                compliance. Items marked{" "}
                <code className="font-mono">[TODO: ...]</code> (including legal
                entity identity, Grievance Officer details, external AI provider
                data-processing terms, and finalized retention schedules) must be
                completed and reviewed by qualified legal counsel before production
                launch.
              </p>
            </div>
          </div>

          <div className="mt-8 max-w-3xl space-y-10 text-sm leading-7 text-[#475467]">
            {/* 1. Introduction */}
            <section id="introduction" className="scroll-mt-24 space-y-3">
              <h2 className="text-lg font-semibold tracking-tight text-[#17212B]">
                1. Introduction
              </h2>
              <p>
                Support Ticket Triage Copilot is a web-based customer support
                operations workspace built with a Next.js frontend, a FastAPI
                backend, and a PostgreSQL database. It helps authorized support{" "}
                <strong className="font-semibold text-[#17212B]">Agents</strong> and{" "}
                <strong className="font-semibold text-[#17212B]">
                  Administrators (Admins)
                </strong>{" "}
                register and verify accounts, classify incoming support messages,
                detect urgency and priority, draft editable replies, assign and
                track ticket lifecycles, monitor Service Level Agreements (SLAs),
                and review operational analytics.
              </p>
              <p>
                The Application is strictly an assistive internal triage workspace:
                it does not automatically send replies to end customers, issue
                financial refunds, or make unreviewed autonomous customer
                commitments. Because both staff account records and customer-submitted
                support inquiries may contain personal data, protecting the
                confidentiality, integrity, and appropriate scope of that
                information is central to how the system is engineered.
              </p>
              <p>
                <strong className="font-semibold text-[#17212B]">Scope:</strong>{" "}
                This Privacy Policy applies to all pages, APIs, authentication
                flows, email verification workflows, ticket storage, analytics
                views, and CSV exports provided by Support Ticket Triage Copilot. It
                applies to registered Agents, Admins, and visitors accessing public
                informational or authentication routes, as well as personal data
                incidentally included inside support ticket text submitted by
                authorized workspace users.
              </p>
            </section>

            {/* 2. Information We Collect */}
            <section id="information-we-collect" className="scroll-mt-24 space-y-4">
              <h2 className="text-lg font-semibold tracking-tight text-[#17212B]">
                2. Information We Collect
              </h2>
              <p>
                We collect and store only the categories of information required
                to operate the Application&apos;s implemented features:
              </p>

              <div className="space-y-4">
                <div className="rounded-md border border-[#E4E7EC] bg-[#F7F8FA]/60 p-4">
                  <h3 className="text-sm font-semibold text-[#17212B]">
                    2.1 Account Information
                  </h3>
                  <ul className="mt-2 list-disc space-y-1.5 pl-5">
                    <li>
                      <strong className="font-semibold text-[#17212B]">
                        Full Name:
                      </strong>{" "}
                      Provided during account registration (up to 100 characters)
                      and displayed in workspace headers, ticket assignment views,
                      status history, and Admin analytics.
                    </li>
                    <li>
                      <strong className="font-semibold text-[#17212B]">
                        Email Address:
                      </strong>{" "}
                      Normalized to lowercase, used as your unique login
                      identifier, email OTP delivery address, and Admin user
                      management identifier.
                    </li>
                    <li>
                      <strong className="font-semibold text-[#17212B]">
                        Password Hash:
                      </strong>{" "}
                      Passwords are hashed on the server using{" "}
                      <strong className="font-semibold text-[#17212B]">
                        Argon2id
                      </strong>{" "}
                      prior to persistence. Plaintext passwords are never stored
                      in PostgreSQL or written to application logs.
                    </li>
                    <li>
                      <strong className="font-semibold text-[#17212B]">
                        Role &amp; Account Status:
                      </strong>{" "}
                      Assigned role (<code className="font-mono">agent</code> or{" "}
                      <code className="font-mono">admin</code>), active status flag
                      (<code className="font-mono">is_active</code>), email
                      verification flag (<code className="font-mono">is_verified</code>),
                      verification timestamp, and account creation/update
                      timestamps.
                    </li>
                  </ul>
                </div>

                <div className="rounded-md border border-[#E4E7EC] bg-[#F7F8FA]/60 p-4">
                  <h3 className="text-sm font-semibold text-[#17212B]">
                    2.2 Authentication &amp; Verification Information
                  </h3>
                  <ul className="mt-2 list-disc space-y-1.5 pl-5">
                    <li>
                      <strong className="font-semibold text-[#17212B]">
                        Email Verification OTP Metadata:
                      </strong>{" "}
                      When you register or request a verification resend, the
                      server generates a 6-digit one-time passcode (OTP) and stores
                      only a keyed{" "}
                      <strong className="font-semibold text-[#17212B]">
                        HMAC-SHA256 digest
                      </strong>{" "}
                      bound to your user ID, along with creation time, expiration
                      time (default 10 minutes), last-sent timestamp, failed
                      attempt count (maximum 5), consumed timestamp, and
                      invalidation timestamp. Plaintext OTP codes are never
                      persisted in the database.
                    </li>
                    <li>
                      <strong className="font-semibold text-[#17212B]">
                        Session &amp; Security Records:
                      </strong>{" "}
                      Signed JSON Web Token (JWT) session identifiers and CSRF
                      tokens issued during sign-in (described in Section 4),
                      together with temporary in-memory rate-limiting counters to
                      block repeated failed logins and excessive OTP resend
                      requests.
                    </li>
                  </ul>
                </div>

                <div className="rounded-md border border-[#E4E7EC] bg-[#F7F8FA]/60 p-4">
                  <h3 className="text-sm font-semibold text-[#17212B]">
                    2.3 Support Ticket Information
                  </h3>
                  <ul className="mt-2 list-disc space-y-1.5 pl-5">
                    <li>
                      <strong className="font-semibold text-[#17212B]">
                        Submitted Ticket Content:
                      </strong>{" "}
                      Raw support ticket message text entered by an authenticated
                      user (up to 10,000 characters), which may include
                      customer-provided details such as order references, account
                      descriptions, or contact details pasted into the ticket.
                    </li>
                    <li>
                      <strong className="font-semibold text-[#17212B]">
                        Triage &amp; AI Output Fields:
                      </strong>{" "}
                      Predicted category (<code className="font-mono">topic</code>),
                      urgency tier (<code className="font-mono">urgency</code>),
                      numeric priority score (1–4), model confidence estimate,
                      grounded classification reason/summary, suggested next step,
                      editable draft reply, human-review flag, provider
                      identifier, and deterministic-fallback indicator.
                    </li>
                    <li>
                      <strong className="font-semibold text-[#17212B]">
                        Workflow, Assignment &amp; SLA History:
                      </strong>{" "}
                      Submitting user ID, assigned Agent ID, assigning Admin ID,
                      assignment audit trail, lifecycle status transitions and
                      agent notes, first-response timestamp and responder user ID,
                      resolution timestamp, SLA deadline timestamps, SLA escalation
                      audit events, in-app notification records, and{" "}
                      <code className="font-mono">ticket_audit_events</code>{" "}
                      (recording lifecycle, feedback-link, and review actions
                      without raw feedback tokens or customer comments).
                    </li>
                    <li>
                      <strong className="font-semibold text-[#17212B]">
                        Customer Feedback Links &amp; Ratings (Optional):
                      </strong>{" "}
                      When an Admin or assigned Agent generates a feedback link
                      for a resolved or closed ticket, PostgreSQL stores only an
                      HMAC-SHA256 hash of the random one-time token (never the raw
                      token), expiration metadata, creator/revocation user IDs, and
                      usage timestamps in{" "}
                      <code className="font-mono">ticket_feedback_tokens</code>.
                      When a customer submits the public feedback form, the
                      Application records a 1–5 star rating, an optional comment
                      (up to <code className="font-mono">FEEDBACK_COMMENT_MAX_LENGTH</code>,
                      default 1,000 characters), and submission timestamp in{" "}
                      <code className="font-mono">customer_ticket_feedback</code>.
                      The public form does not request customer names, email
                      addresses, or phone numbers.
                    </li>
                    <li>
                      <strong className="font-semibold text-[#17212B]">
                        Immutable AI Snapshots &amp; Internal Quality Reviews:
                      </strong>{" "}
                      Each triage classification and Knowledge Base-assisted draft
                      creates an immutable versioned snapshot in{" "}
                      <code className="font-mono">ai_outputs</code> alongside
                      internal staff evaluations in{" "}
                      <code className="font-mono">ai_output_reviews</code>{" "}
                      (usage outcomes such as accepted/edited/rejected, triage
                      correctness labels, and Admin 5-dimension quality rubric
                      scores and internal review notes), together with operational AI
                      generation audit records in{" "}
                      <code className="font-mono">ai_generations</code> (provider,
                      model identifier, prompt/template version identifier, input
                      and output languages, RAG flag, start/completion timestamps,
                      duration, terminal status, and constant safe error codes—never
                      secret system prompts, API keys, or hidden reasoning) and
                      Knowledge Base source citations in{" "}
                      <code className="font-mono">ai_generation_sources</code>{" "}
                      (document ID, version number, SHA-256 chunk content
                      fingerprint, rank, and similarity score).
                    </li>
                  </ul>
                </div>

                <div className="rounded-md border border-[#E4E7EC] bg-[#F7F8FA]/60 p-4">
                  <h3 className="text-sm font-semibold text-[#17212B]">
                    2.4 Technical Information
                  </h3>
                  <ul className="mt-2 list-disc space-y-1.5 pl-5">
                    <li>
                      <strong className="font-semibold text-[#17212B]">
                        Ephemeral Client IP Rate Limiting:
                      </strong>{" "}
                      Client IP addresses are read from incoming authentication
                      requests and held temporarily in process memory solely to
                      enforce sliding-window rate limits on failed login attempts
                      and OTP resend requests. The Application does not persist
                      client IP addresses in PostgreSQL user or ticket tables.
                    </li>
                    <li>
                      <strong className="font-semibold text-[#17212B]">
                        Application Security &amp; Diagnostic Logs:
                      </strong>{" "}
                      Server logs record administrative role/status changes,
                      ticket assignment and lifecycle status transitions, SLA
                      policy updates, first-response confirmations, and background
                      SLA checker exception class names. The Application does not
                      perform browser or device fingerprinting, nor does it use
                      behavioral analytics trackers.
                    </li>
                  </ul>
                </div>
              </div>
            </section>

            {/* 3. Automatically Collected Information */}
            <section
              id="automatically-collected-information"
              className="scroll-mt-24 space-y-3"
            >
              <h2 className="text-lg font-semibold tracking-tight text-[#17212B]">
                3. Automatically Collected Information
              </h2>
              <p>
                When you interact with the Application, certain technical and
                operational records are generated automatically as part of normal
                system execution:
              </p>
              <ul className="list-disc space-y-1.5 pl-5">
                <li>
                  <strong className="font-semibold text-[#17212B]">
                    Audit &amp; Activity Trails:
                  </strong>{" "}
                  PostgreSQL automatically records UTC timestamps and acting user
                  IDs when tickets are created, assigned or reassigned,
                  transitioned across statuses, marked for first response, or when
                  SLA escalation warnings/breaches occur.
                </li>
                <li>
                  <strong className="font-semibold text-[#17212B]">
                    Security &amp; Rate-Limit Events:
                  </strong>{" "}
                  In-memory sliding-window counters temporarily record timestamps
                  of failed sign-ins (keyed by client IP and normalized email) and
                  OTP resend requests (keyed by client IP), and server security
                  logs record Admin mutations and SLA background scan summaries.
                </li>
                <li>
                  <strong className="font-semibold text-[#17212B]">
                    Error &amp; Health Diagnostics:
                  </strong>{" "}
                  The Application captures unhandled error class names in server
                  logs for troubleshooting while returning generic error responses
                  to browsers without exposing stack traces or internal SQL.
                  Standard web server or hosting infrastructure layers (such as
                  Uvicorn, Next.js, or reverse proxies) may also transiently log
                  HTTP method, path, status code, and request timing.
                </li>
              </ul>
              <p>
                This technical information is processed solely to maintain
                application reliability, monitor and prevent unauthorized access
                or abuse, troubleshoot operational faults, and analyze aggregate
                system performance.
              </p>
            </section>

            {/* 4. Cookies and Session Management */}
            <section id="cookies-and-sessions" className="scroll-mt-24 space-y-3">
              <h2 className="text-lg font-semibold tracking-tight text-[#17212B]">
                4. Cookies and Session Management
              </h2>
              <p>
                The Application uses{" "}
                <strong className="font-semibold text-[#17212B]">
                  strictly essential cookies only
                </strong>{" "}
                to maintain authenticated sessions and protect state-changing API
                requests against Cross-Site Request Forgery (CSRF). We do not use
                advertising, marketing, cross-site tracking, or third-party
                analytics cookies.
              </p>

              <div className="overflow-x-auto rounded-md border border-[#E4E7EC]">
                <table className="min-w-full divide-y divide-[#E4E7EC] text-left text-xs">
                  <thead className="bg-[#F7F8FA] font-semibold uppercase tracking-wide text-[#667085]">
                    <tr>
                      <th className="px-4 py-2.5">Cookie Name</th>
                      <th className="px-4 py-2.5">Purpose</th>
                      <th className="px-4 py-2.5">Attributes &amp; Expiry</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-[#E4E7EC] bg-white">
                    <tr>
                      <td className="px-4 py-3 font-mono font-semibold text-[#17212B]">
                        sttc_session
                      </td>
                      <td className="px-4 py-3">
                        Stores a signed HS256 JWT identifying your authenticated
                        account (<code className="font-mono">sub</code>,{" "}
                        <code className="font-mono">email</code>, issued/expiry
                        timestamps).
                      </td>
                      <td className="px-4 py-3">
                        <code className="font-mono">HttpOnly</code>,{" "}
                        <code className="font-mono">SameSite=lax</code> (configurable),{" "}
                        <code className="font-mono">Secure</code> over HTTPS; default
                        expiry 1,440 minutes (24 hours), cleared on sign-out.
                      </td>
                    </tr>
                    <tr>
                      <td className="px-4 py-3 font-mono font-semibold text-[#17212B]">
                        sttc_csrf
                      </td>
                      <td className="px-4 py-3">
                        Double-submit CSRF protection token matched against the{" "}
                        <code className="font-mono">X-CSRF-Token</code> header and
                        request origin on POST/PUT/PATCH mutations.
                      </td>
                      <td className="px-4 py-3">
                        Readable by client script for header submission,{" "}
                        <code className="font-mono">SameSite=lax</code>; matches
                        session expiry (default 24 hours), cleared on sign-out.
                      </td>
                    </tr>
                  </tbody>
                </table>
              </div>

              <p>
                <strong className="font-semibold text-[#17212B]">
                  Browser Controls &amp; Consequences of Disabling Cookies:
                </strong>{" "}
                Most web browsers allow you to view, block, or delete cookies via
                browser privacy settings. Because both cookies listed above are
                strictly essential for authentication and CSRF protection, blocking
                or deleting them will prevent you from signing in, maintaining an
                active session, triaging tickets, or exporting reports. Public
                pages (Home, Sign in, Registration, Email Verification, Privacy
                Policy, and Terms) remain viewable without an active session
                cookie.
              </p>
            </section>

            {/* 5. How We Use Your Information */}
            <section id="how-we-use-information" className="scroll-mt-24 space-y-3">
              <h2 className="text-lg font-semibold tracking-tight text-[#17212B]">
                5. How We Use Your Information
              </h2>
              <p>
                Information processed by Support Ticket Triage Copilot is used
                exclusively to operate and secure the support triage platform for
                the following purposes:
              </p>
              <ul className="list-disc space-y-1.5 pl-5">
                <li>
                  <strong className="font-semibold text-[#17212B]">
                    Account Registration &amp; Email OTP Verification:
                  </strong>{" "}
                  Creating Agent accounts, verifying email ownership via
                  single-use 6-digit OTP codes, and preventing unverified logins.
                </li>
                <li>
                  <strong className="font-semibold text-[#17212B]">
                    Authentication, Authorization &amp; Role Management:
                  </strong>{" "}
                  Verifying passwords, issuing signed session cookies, enforcing
                  CSRF validation, and allowing Admins to manage user roles (
                  <code className="font-mono">admin</code> /{" "}
                  <code className="font-mono">agent</code>) and active/disabled
                  account states.
                </li>
                <li>
                  <strong className="font-semibold text-[#17212B]">
                    Support Ticket Processing &amp; AI Assistance:
                  </strong>{" "}
                  Classifying ticket categories across the support taxonomy,
                  detecting urgency and priority scores, flagging potential
                  security/privacy signals or low-confidence tickets for mandatory
                  human review, generating concise reasoning summaries, and
                  preparing editable first-reply drafts.
                </li>
                <li>
                  <strong className="font-semibold text-[#17212B]">
                    Ticket Assignment, Workload &amp; Lifecycle Tracking:
                  </strong>{" "}
                  Routing tickets to verified active Agents, balancing active
                  workloads, and maintaining chronological status and assignment
                  audit histories.
                </li>
                <li>
                  <strong className="font-semibold text-[#17212B]">
                    SLA Monitoring, Escalation &amp; Notifications:
                  </strong>{" "}
                  Computing first-response and resolution deadlines from urgency
                  policies, detecting at-risk or breached targets, and delivering
                  in-app escalation notifications.
                </li>
                <li>
                  <strong className="font-semibold text-[#17212B]">
                    Analytics &amp; CSV Reporting:
                  </strong>{" "}
                  Producing role-scoped operational metrics, trend charts, SLA
                  compliance summaries, and formula-safe CSV exports directly from
                  persisted database records.
                </li>
                <li>
                  <strong className="font-semibold text-[#17212B]">
                    Security, Abuse Prevention &amp; Troubleshooting:
                  </strong>{" "}
                  Enforcing login and OTP rate limits, detecting unauthorized
                  access attempts, and diagnosing application or database errors.
                </li>
              </ul>
            </section>

            {/* 6. AI Processing and Third-Party AI Services */}
            <section id="ai-processing" className="scroll-mt-24 space-y-3">
              <h2 className="text-lg font-semibold tracking-tight text-[#17212B]">
                6. AI Processing and Third-Party AI Services
              </h2>
              <p>
                Support Ticket Triage Copilot uses automated analysis to assist
                human support staff when a ticket is submitted to{" "}
                <code className="font-mono">POST /api/v1/triage</code>, when an
                authorized user requests Knowledge Base-assisted drafting via{" "}
                <code className="font-mono">
                  POST /api/v1/tickets/&#123;ticket_id&#125;/ai/knowledge-assist
                </code>{" "}
                or searches published documentation via{" "}
                <code className="font-mono">GET /api/v1/knowledge/search</code>{" "}
                (or when an authorized user runs the synthetic benchmark
                evaluation).
              </p>
              <ul className="list-disc space-y-1.5 pl-5">
                <li>
                  <strong className="font-semibold text-[#17212B]">
                    How Ticket Content Is Processed:
                  </strong>{" "}
                  Submitted ticket text is evaluated to predict one of six support
                  categories (<code className="font-mono">billing</code>,{" "}
                  <code className="font-mono">technical_issue</code>,{" "}
                  <code className="font-mono">account_access</code>,{" "}
                  <code className="font-mono">order_delivery</code>,{" "}
                  <code className="font-mono">cancellation</code>, or{" "}
                  <code className="font-mono">other</code>), assign an urgency
                  tier and priority score (1–4), output a confidence score,
                  produce a grounded explanation summary, recommend a next step,
                  and generate an editable draft reply. Security/privacy signals
                  and low confidence (&lt; 0.65) automatically trigger a{" "}
                  <code className="font-mono">human_review_required</code> flag.
                </li>
                <li>
                  <strong className="font-semibold text-[#17212B]">
                    External LLM Provider Integration:
                  </strong>{" "}
                  When a valid external model API key is configured (specifically
                  Google&apos;s Gemini REST API via{" "}
                  <code className="font-mono">GEMINI_API_KEY</code> and{" "}
                  <code className="font-mono">LLM_MODEL</code>), the backend sends
                  the system triage instructions and the submitted{" "}
                  <strong className="font-semibold text-[#17212B]">
                    ticket text
                  </strong>{" "}
                  over HTTPS to Google&apos;s Generative Language API (and, if the
                  first JSON response fails schema validation, sends one repair
                  prompt containing the ticket text and validation error). Account
                  passwords, password hashes, OTP codes, user lists, and session
                  cookies are{" "}
                  <strong className="font-semibold text-[#17212B]">not</strong>{" "}
                  transmitted to the LLM provider.
                </li>
                <li>
                  <strong className="font-semibold text-[#17212B]">
                    Knowledge Base Retrieval &amp; Embeddings (RAG):
                  </strong>{" "}
                  When Admins upload or re-index Knowledge Base documents, extracted
                  text chunks (plus subsequent Agent search queries or ticket text
                  during Knowledge Base assistance) are converted into embedding
                  vectors. When{" "}
                  <code className="font-mono">EMBEDDING_PROVIDER=gemini</code> and
                  a valid{" "}
                  <code className="font-mono">EMBEDDING_API_KEY</code> or{" "}
                  <code className="font-mono">GEMINI_API_KEY</code> is configured,
                  those document chunks and retrieval queries are sent over HTTPS
                  to Google&apos;s Generative Language Embeddings API (and retrieved
                  published excerpts plus ticket text are sent to the configured
                  Gemini LLM to draft citation-backed replies). When no external
                  embedding or LLM key is configured, the backend uses a local{" "}
                  <code className="font-mono">local_lexical_fallback</code>{" "}
                  vectorizer and excerpt-grounded fallback without calling any
                  external AI service.
                </li>
                <li>
                  <strong className="font-semibold text-[#17212B]">
                    Multilingual Language Detection &amp; On-Demand Translation:
                  </strong>{" "}
                  Incoming tickets may undergo language detection via{" "}
                  <code className="font-mono">POST /api/v1/triage</code> or{" "}
                  <code className="font-mono">
                    POST /api/v1/tickets/&#123;ticket_id&#125;/detect-language
                  </code>
                  , and authorized staff may request on-demand translation via{" "}
                  <code className="font-mono">
                    POST /api/v1/tickets/&#123;ticket_id&#125;/translate
                  </code>{" "}
                  or draft replies in a selected customer language. When{" "}
                  <code className="font-mono">GEMINI_API_KEY</code> is configured,
                  ticket text is sent to the configured Gemini LLM for detection,
                  faithful translation, or multilingual reply drafting. Original
                  ticket text is always preserved verbatim; PostgreSQL stores only
                  <code className="font-mono">detected_language_code</code>,{" "}
                  <code className="font-mono">detected_language_name</code>, and{" "}
                  <code className="font-mono">language_detected_at</code> (ad-hoc
                  agent translations are returned on demand and not permanently
                  stored in PostgreSQL). Without an API key, script-level detection
                  runs locally and live translation is unavailable.
                </li>
                <li>
                  <strong className="font-semibold text-[#17212B]">
                    Deterministic Fallback Mode:
                  </strong>{" "}
                  When no external LLM API key is configured—or if the external
                  provider times out, rate-limits, rejects credentials, or fails—the
                  Application automatically runs a local rule-based{" "}
                  <code className="font-mono">deterministic_fallback</code>{" "}
                  engine on the backend without sending ticket text to any
                  external AI service, and clearly discloses fallback usage on the
                  ticket record.
                </li>
                <li>
                  <strong className="font-semibold text-[#17212B]">
                    Provider Data Retention &amp; Model-Training Notice:
                  </strong>{" "}
                  When an external AI provider is enabled, whether that provider
                  temporarily retains prompts/outputs for abuse monitoring, logs
                  API payloads, or uses submitted content to train or improve its
                  models depends on the deployment owner&apos;s API plan (e.g.,
                  paid/enterprise API tier vs. free tier), regional configuration,
                  and Google&apos;s governing API terms and privacy policy.{" "}
                  <strong className="font-semibold text-[#17212B]">
                    We cannot and do not guarantee that an external LLM provider
                    will not retain or train on submitted ticket text unless the
                    deployment operator has verified and executed appropriate
                    contractual terms with that provider.
                  </strong>
                </li>
                <li>
                  <strong className="font-semibold text-[#17212B]">
                    Operator Guidance on Sensitive Inputs:
                  </strong>{" "}
                  Support staff should avoid pasting unnecessary personal
                  identifiers, payment card numbers, government IDs, or passwords
                  into ticket text unless permitted by your organisation&apos;s
                  approved AI provider agreement.{" "}
                  <span className="font-medium text-[#17212B]">
                    [TODO: Document the active deployment&apos;s Gemini API billing
                    tier, zero-data-retention / non-training status, and any
                    applicable Data Processing Addendum (DPA).]
                  </span>
                </li>
                <li>
                  <strong className="font-semibold text-[#17212B]">
                    Customer Feedback &amp; Internal AI Quality Reviews:
                  </strong>{" "}
                  Customer satisfaction ratings, optional comments, and internal
                  staff AI quality evaluations are stored in PostgreSQL strictly
                  for operational reporting and quality auditing and are not
                  submitted to external LLM providers for automated model
                  training.
                </li>
              </ul>
            </section>

            {/* 7. Data Retention */}
            <section id="data-retention" className="scroll-mt-24 space-y-3">
              <h2 className="text-lg font-semibold tracking-tight text-[#17212B]">
                7. Data Retention
              </h2>
              <p>
                Based on the current technical implementation, persisted records
                remain in PostgreSQL until removed or superseded by an administrator
                or database maintenance procedure:
              </p>
              <ul className="list-disc space-y-1.5 pl-5">
                <li>
                  <strong className="font-semibold text-[#17212B]">
                    Account Information:
                  </strong>{" "}
                  Retained while your account exists. When an Admin disables an
                  account (<code className="font-mono">is_active = false</code>),
                  sign-in and active sessions are blocked immediately, while user
                  profile metadata remains stored to preserve referential
                  integrity for ticket assignment and status audit history.{" "}
                  <span className="font-medium text-[#17212B]">
                    [TODO: Specify account retention period after deactivation or
                    closure request.]
                  </span>
                </li>
                <li>
                  <strong className="font-semibold text-[#17212B]">
                    OTP Verification Records:
                  </strong>{" "}
                  Each 6-digit OTP expires after{" "}
                  <code className="font-mono">OTP_EXPIRY_MINUTES</code> (default 10
                  minutes) and is invalidated immediately upon resend, consumption,
                  or 5 failed attempts. Expired or consumed OTP metadata rows
                  (containing only the HMAC digest and timestamps, never the
                  plaintext OTP) remain in{" "}
                  <code className="font-mono">email_verification_otps</code>{" "}
                  because no automated background purge job is currently implemented.{" "}
                  <span className="font-medium text-[#17212B]">
                    [TODO: Specify scheduled purge window for expired/consumed OTP
                    rows.]
                  </span>
                </li>
                <li>
                  <strong className="font-semibold text-[#17212B]">
                    Customer Feedback Tokens, Ratings &amp; AI Evaluation Records:
                  </strong>{" "}
                  One-time customer feedback tokens expire after{" "}
                  <code className="font-mono">FEEDBACK_TOKEN_EXPIRY_DAYS</code>{" "}
                  (default 30 days) and are immediately invalidated if regenerated,
                  explicitly revoked, consumed by submission, or when the ticket is
                  reopened from resolved/closed status. Submitted ratings, optional
                  comments, immutable <code className="font-mono">ai_outputs</code>,{" "}
                  <code className="font-mono">ai_generations</code>,{" "}
                  <code className="font-mono">ai_generation_sources</code>,{" "}
                  <code className="font-mono">ai_output_reviews</code>, and{" "}
                  <code className="font-mono">ticket_audit_events</code> remain in
                  PostgreSQL until removed by an administrator (with{" "}
                  <code className="font-mono">ondelete=&quot;SET NULL&quot;</code>{" "}
                  document references so deleted Knowledge Base documents do not
                  leave broken audit foreign keys).{" "}
                  <span className="font-medium text-[#17212B]">
                    [TODO: Specify retention period for customer feedback
                    comments, AI generation audit records, and internal AI review records.]
                  </span>
                </li>
                <li>
                  <strong className="font-semibold text-[#17212B]">
                    Support Tickets, Status/Assignment/SLA History &amp;
                    Notifications:
                  </strong>{" "}
                  Persisted in PostgreSQL indefinitely unless deleted by an
                  administrator or database retention script.{" "}
                  <span className="font-medium text-[#17212B]">
                    [TODO: Specify active, resolved/closed ticket, SLA audit, and
                    notification retention periods.]
                  </span>
                </li>
                <li>
                  <strong className="font-semibold text-[#17212B]">
                    Authentication &amp; Security Logs:
                  </strong>{" "}
                  In-memory rate-limiter buckets automatically prune expired
                  entries after their sliding window (60 seconds for login
                  attempts; 1 hour for OTP resend IPs) and clear on server
                  restart. Application security log retention depends on the host
                  environment&apos;s log rotation policy.{" "}
                  <span className="font-medium text-[#17212B]">
                    [TODO: Specify server/infrastructure log retention period.]
                  </span>
                </li>
                <li>
                  <strong className="font-semibold text-[#17212B]">
                    Knowledge Base Documents, Embeddings &amp; Audit Logs:
                  </strong>{" "}
                  Uploaded Knowledge Base files (stored in private backend disk
                  storage outside public web directories), extracted text, and
                  vectorized chunks in PostgreSQL remain stored until archived,
                  re-indexed (which replaces outdated chunk versions upon
                  success), or deleted by an Admin. Deleting a document
                  immediately removes its database document row, indexed chunks,
                  and stored source file, while lightweight{" "}
                  <code className="font-mono">knowledge_audit_logs</code>{" "}
                  entries (document ID, actor ID, action, timestamp) are
                  retained without document contents for administrative
                  traceability.
                </li>
                <li>
                  <strong className="font-semibold text-[#17212B]">
                    Deletion &amp; Legal Obligations:
                  </strong>{" "}
                  Note that database foreign keys on status and assignment audit
                  trails restrict direct deletion of user rows that authored
                  historical transitions; full erasure requires anonymization or
                  coordinated deletion workflows managed by an administrator,
                  subject to any applicable statutory, audit, or dispute-resolution
                  retention obligations.{" "}
                  <span className="font-medium text-[#17212B]">
                    [TODO: Define and implement formal account erasure /
                    anonymization procedure.]
                  </span>
                </li>
              </ul>
            </section>

            {/* 8. Sharing of Personal Information */}
            <section id="sharing-of-information" className="scroll-mt-24 space-y-3">
              <h2 className="text-lg font-semibold tracking-tight text-[#17212B]">
                8. Sharing of Personal Information
              </h2>
              <p>
                We do not sell or rent personal information to third-party
                advertisers or data brokers. However, operating the Application
                requires sharing specific categories of data with authorized
                internal personnel and external infrastructure/service providers
                strictly as necessary for functionality or legal compliance:
              </p>
              <ul className="list-disc space-y-1.5 pl-5">
                <li>
                  <strong className="font-semibold text-[#17212B]">
                    Authorized Administrators &amp; Assigned Agents:
                  </strong>{" "}
                  Admins can view organization-wide user accounts, tickets,
                  workload metrics, internal AI quality reviews, and analytics.
                  Agents can access only tickets assigned to them (and unassigned
                  tickets they created), cannot read other agents&apos; private usage
                  review notes, and their Agent analytics and CSV exports are
                  strictly scoped on the server. Public feedback links expose no
                  ticket content, customer contact details, staff identities, or
                  internal AI review notes.
                </li>
                <li>
                  <strong className="font-semibold text-[#17212B]">
                    SMTP Email Service Provider:
                  </strong>{" "}
                  When SMTP credentials are configured, your email address, first
                  name, and verification OTP are transmitted to the configured SMTP
                  provider solely to deliver account verification emails.{" "}
                  <span className="font-medium text-[#17212B]">
                    [TODO: Name configured SMTP provider]
                  </span>
                </li>
                <li>
                  <strong className="font-semibold text-[#17212B]">
                    External AI / LLM Provider:
                  </strong>{" "}
                  When external AI API keys are configured, submitted ticket text,
                  Knowledge Base document chunks (during indexing/re-indexing),
                  knowledge search queries, and retrieved published excerpts (during
                  RAG assistance) are shared with the external AI provider (Google
                  Gemini API) as detailed in Section 6.
                </li>
                <li>
                  <strong className="font-semibold text-[#17212B]">
                    Hosting &amp; Database Infrastructure Providers:
                  </strong>{" "}
                  Application servers and PostgreSQL databases may run on cloud or
                  managed hosting providers contracted by the deployment owner.{" "}
                  <span className="font-medium text-[#17212B]">
                    [TODO: Specify hosting and managed PostgreSQL providers &amp;
                    regions]
                  </span>
                </li>
                <li>
                  <strong className="font-semibold text-[#17212B]">
                    Government, Law Enforcement, or Regulatory Authorities:
                  </strong>{" "}
                  Information may be disclosed where required to comply with
                  applicable law, valid legal process, court orders, or lawful
                  requests from competent public authorities.
                </li>
              </ul>
            </section>

            {/* 9. Data Security */}
            <section id="data-security" className="scroll-mt-24 space-y-3">
              <h2 className="text-lg font-semibold tracking-tight text-[#17212B]">
                9. Data Security
              </h2>
              <p>
                The Application implements technical and access-control safeguards
                in its codebase to protect stored data against unauthorized access,
                disclosure, or modification:
              </p>
              <ul className="list-disc space-y-1.5 pl-5">
                <li>
                  <strong className="font-semibold text-[#17212B]">
                    Cryptographic Password &amp; OTP Protection:
                  </strong>{" "}
                  Passwords are hashed using{" "}
                  <strong className="font-semibold text-[#17212B]">Argon2id</strong>{" "}
                  with dummy-hash timing mitigation on unknown emails. Verification
                  OTPs are generated with Python&apos;s{" "}
                  <code className="font-mono">secrets</code> module and stored only
                  as keyed HMAC-SHA256 digests compared in constant time.
                </li>
                <li>
                  <strong className="font-semibold text-[#17212B]">
                    Email Verification Gate &amp; Rate Limiting:
                  </strong>{" "}
                  Unverified accounts are blocked from signing in and accessing
                  protected APIs. Login brute-force protection and OTP resend
                  cooldown/hourly caps mitigate automated abuse.
                </li>
                <li>
                  <strong className="font-semibold text-[#17212B]">
                    Session &amp; CSRF Controls:
                  </strong>{" "}
                  Sessions use signed HS256 JWTs stored in{" "}
                  <code className="font-mono">HttpOnly</code> cookies, paired with
                  double-submit <code className="font-mono">X-CSRF-Token</code>{" "}
                  checks and strict non-wildcard CORS{" "}
                  <code className="font-mono">Origin</code>/
                  <code className="font-mono">Referer</code> validation.
                </li>
                <li>
                  <strong className="font-semibold text-[#17212B]">
                    Server-Side Role &amp; Row-Level Authorization:
                  </strong>{" "}
                  FastAPI dependencies enforce active, verified account checks,
                  Admin-only endpoints reject Agent requests with{" "}
                  <code className="font-mono">403 Forbidden</code>, and Agent
                  ticket, analytics, and CSV export queries enforce user scoping on
                  the server before aggregation.
                </li>
                <li>
                  <strong className="font-semibold text-[#17212B]">
                    Database &amp; Export Safeguards:
                  </strong>{" "}
                  Queries use parameterized SQLAlchemy ORM statements (no raw
                  string SQL concatenation), API responses strip password hashes
                  and secrets, and CSV exports sanitize untrusted text cells
                  against spreadsheet formula injection while excluding emails and
                  credentials.
                </li>
              </ul>
              <p className="text-xs text-[#667085]">
                No method of electronic transmission or storage is completely
                infallible. The Application does not claim third-party security
                certifications (such as ISO 27001 or SOC 2) or field-level
                database encryption at rest beyond what the deployment
                operator&apos;s PostgreSQL and hosting infrastructure provide.
                Production deployments must run over HTTPS with{" "}
                <code className="font-mono">COOKIE_SECURE=true</code> and strong
                unique secrets.
              </p>
            </section>

            {/* 10. User Rights and Privacy Requests */}
            <section id="user-rights-and-requests" className="scroll-mt-24 space-y-3">
              <h2 className="text-lg font-semibold tracking-tight text-[#17212B]">
                10. User Rights and Privacy Requests
              </h2>
              <p>
                Depending on the jurisdiction in which this Application is deployed
                and your relationship with the operating organisation, you may
                have rights regarding your personal information. In India, personal
                data processing is governed by the{" "}
                <strong className="font-semibold text-[#17212B]">
                  Digital Personal Data Protection Act, 2023 (DPDP Act)
                </strong>{" "}
                and the{" "}
                <strong className="font-semibold text-[#17212B]">
                  Digital Personal Data Protection Rules, 2025
                </strong>{" "}
                (notified on 13 November 2025 under a staggered commencement
                schedule through 13 May 2027), alongside applicable transitional
                provisions of the{" "}
                <strong className="font-semibold text-[#17212B]">
                  Information Technology Act, 2000
                </strong>{" "}
                (including Section 43A and the IT Reasonable Security Practices and
                Procedures and Sensitive Personal Data or Information Rules, 2011).
              </p>
              <p>
                Users (and individuals whose data appears in support records) may
                contact the Application Administrator or designated Privacy/Grievance
                Contact to request:
              </p>
              <ul className="list-disc space-y-1.5 pl-5">
                <li>
                  <strong className="font-semibold text-[#17212B]">
                    Access &amp; Summary Information:
                  </strong>{" "}
                  Confirmation of personal data held in your account profile or
                  associated ticket records.
                </li>
                <li>
                  <strong className="font-semibold text-[#17212B]">
                    Correction &amp; Updating:
                  </strong>{" "}
                  Correction of inaccurate or incomplete personal details (such as
                  name or email updates, noting that self-service profile editing
                  is not currently exposed in the UI and must be handled by an
                  Administrator).
                </li>
                <li>
                  <strong className="font-semibold text-[#17212B]">
                    Account Deactivation or Deletion:
                  </strong>{" "}
                  Requesting deactivation (
                  <code className="font-mono">is_active = false</code>) or
                  erasure/anonymization of personal data where no overriding legal
                  or audit retention requirement applies.
                </li>
                <li>
                  <strong className="font-semibold text-[#17212B]">
                    Withdrawal of Consent:
                  </strong>{" "}
                  Where processing relies on consent, withdrawing consent for
                  future processing (understanding that essential account and
                  session data is required to access the workspace).
                </li>
                <li>
                  <strong className="font-semibold text-[#17212B]">
                    Grievance Redressal:
                  </strong>{" "}
                  Submitting privacy complaints or questions to the designated
                  Grievance Officer / Privacy Contact listed in Section 14, and
                  escalating unresolved complaints to the competent data protection
                  authority (such as the Data Protection Board of India once
                  substantive enforcement provisions apply).
                </li>
              </ul>
              <p className="text-xs text-[#667085]">
                [TODO: Owner must verify applicability of DPDP Act, 2023
                exemptions (such as employment-purpose processing under Section
                7(i)) or other regional laws (e.g., GDPR/UK GDPR) with legal
                counsel prior to production launch.]
              </p>
            </section>

            {/* 11. Third-Party Websites and Services */}
            <section id="third-party-services" className="scroll-mt-24 space-y-3">
              <h2 className="text-lg font-semibold tracking-tight text-[#17212B]">
                11. Third-Party Websites and Services
              </h2>
              <p>
                Support Ticket Triage Copilot integrates with configurable external
                infrastructure services (such as an SMTP email provider and, when
                enabled, Google&apos;s Gemini API) and may store ticket text that
                contains links submitted by customers. Those third-party websites
                and service providers operate independently under their own privacy
                policies, security controls, and terms of service.
              </p>
              <p>
                This Privacy Policy governs only the Support Ticket Triage Copilot
                application itself. We are not responsible for the content,
                availability, or privacy practices of external third-party websites
                or services outside our direct control.
              </p>
            </section>

            {/* 12. Children's Privacy */}
            <section id="childrens-privacy" className="scroll-mt-24 space-y-3">
              <h2 className="text-lg font-semibold tracking-tight text-[#17212B]">
                12. Children&apos;s Privacy
              </h2>
              <p>
                Support Ticket Triage Copilot is a workplace customer-support
                operations tool intended exclusively for adult support agents and
                administrators (18 years of age or older). The Application is not
                directed to children, does not knowingly solicit account
                registrations from minors, and does not provide consumer
                children&apos;s features or behavioral profiling.
              </p>
              <p>
                If an organization handles customer support inquiries involving
                minors, agents and administrators should avoid pasting
                unnecessary personal data of children into free-text ticket fields
                and must ensure appropriate lawful grounds and verifiable
                parental/guardian consent where required under applicable law
                (including Section 9 of the DPDP Act, 2023 once in force). If you
                believe a minor has registered an account without authorization,
                please contact the Privacy Contact listed in Section 14 so the
                account can be disabled and removed.
              </p>
            </section>

            {/* 13. Changes to This Privacy Policy */}
            <section id="changes-to-policy" className="scroll-mt-24 space-y-3">
              <h2 className="text-lg font-semibold tracking-tight text-[#17212B]">
                13. Changes to This Privacy Policy
              </h2>
              <p>
                We may update this Privacy Policy from time to time to reflect
                changes in the Application&apos;s features, external integrations,
                retention schedules, or applicable legal requirements. Whenever
                updates are published, the{" "}
                <strong className="font-semibold text-[#17212B]">
                  Last updated
                </strong>{" "}
                date at the top of this page will be revised.
              </p>
              <p>
                For material changes affecting how personal information is
                processed or shared, the deployment owner will notify registered
                users through an appropriate notice—such as an in-application
                banner, email notice to verified account addresses, or updated
                registration prompt—before or upon the effective date of the
                changes.{" "}
                <span className="font-medium text-[#17212B]">
                  [TODO: Confirm exact material-change notice mechanism for
                  production deployment.]
                </span>
              </p>
            </section>

            {/* 14. Contact Information */}
            <section id="contact-information" className="scroll-mt-24 space-y-3">
              <h2 className="text-lg font-semibold tracking-tight text-[#17212B]">
                14. Contact Information
              </h2>
              <p>
                For privacy questions, data access/correction/deletion requests, or
                grievance redressal, please contact the Application operator using
                the details below:
              </p>

              <dl className="grid grid-cols-1 gap-3 rounded-md border border-[#E4E7EC] bg-[#F7F8FA] p-4 text-xs sm:grid-cols-2">
                <div>
                  <dt className="font-semibold uppercase tracking-wide text-[#667085]">
                    Application / Organisation Name
                  </dt>
                  <dd className="mt-1 font-medium text-[#17212B]">
                    Support Ticket Triage Copilot — [TODO: Insert Organisation /
                    Project Owner Legal Name]
                  </dd>
                </div>
                <div>
                  <dt className="font-semibold uppercase tracking-wide text-[#667085]">
                    Privacy Contact Email
                  </dt>
                  <dd className="mt-1 font-medium text-[#17212B]">
                    [TODO: Insert Privacy Contact Email, e.g., privacy@yourdomain]
                  </dd>
                </div>
                <div>
                  <dt className="font-semibold uppercase tracking-wide text-[#667085]">
                    Grievance Officer / Redressal Contact
                  </dt>
                  <dd className="mt-1 font-medium text-[#17212B]">
                    [TODO: Insert Grievance Officer Name, Designation &amp; Email]
                  </dd>
                </div>
                <div>
                  <dt className="font-semibold uppercase tracking-wide text-[#667085]">
                    Official Business Address &amp; Jurisdiction
                  </dt>
                  <dd className="mt-1 font-medium text-[#17212B]">
                    [TODO: Insert Official Business Address, City, State, PIN /
                    Country &amp; Governing Jurisdiction]
                  </dd>
                </div>
              </dl>
            </section>
          </div>
        </article>
      </div>
    </div>
  );
}
