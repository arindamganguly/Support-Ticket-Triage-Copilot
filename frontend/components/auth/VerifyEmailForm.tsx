"use client";

import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { FormEvent, useEffect, useState } from "react";
import {
  AlertCircle,
  ArrowLeft,
  CheckCircle2,
  Loader2,
  MailCheck,
  RefreshCw,
} from "lucide-react";
import {
  ApiError,
  resendVerificationOtp,
  verifyEmailOtp,
} from "@/lib/api";
import { isValidEmail, maskEmail } from "@/lib/auth";
import { useAuth } from "./AuthProvider";

const COOLDOWN_SECONDS = 60;

export function VerifyEmailForm() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const { status, user } = useAuth();

  const initialEmail = (searchParams.get("email") || "").trim().toLowerCase();
  const initialSentParam = searchParams.get("sent");
  const initialFrom = searchParams.get("from");

  const [email, setEmail] = useState(initialEmail);
  const [editingEmail, setEditingEmail] = useState(!initialEmail);
  const [otp, setOtp] = useState("");
  const [cooldown, setCooldown] = useState(
    initialEmail && initialSentParam === "1" ? COOLDOWN_SECONDS : 0
  );
  const [submitting, setSubmitting] = useState(false);
  const [resending, setResending] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [infoMessage, setInfoMessage] = useState<string | null>(() => {
    if (initialSentParam === "0" && initialEmail) {
      return "Your account was created, but the verification email could not be sent automatically. Click Resend code below to request a new code.";
    }
    if (initialFrom === "login" && initialEmail) {
      return "Your email address is not verified yet. Enter your verification code or click Resend code to receive a fresh 6-digit code.";
    }
    return null;
  });
  const [verifiedSuccess, setVerifiedSuccess] = useState(false);

  useEffect(() => {
    if (status === "authenticated" && user?.is_verified) {
      router.replace(user.role === "admin" ? "/admin" : "/dashboard");
    }
  }, [status, user, router]);

  useEffect(() => {
    if (cooldown <= 0) return;
    const timer = setInterval(() => {
      setCooldown((prev) => (prev > 1 ? prev - 1 : 0));
    }, 1000);
    return () => clearInterval(timer);
  }, [cooldown]);

  function handleOtpChange(rawValue: string) {
    const digitsOnly = rawValue.replace(/\D/g, "").slice(0, 6);
    setOtp(digitsOnly);
  }

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (submitting || verifiedSuccess) return;

    const trimmedEmail = email.trim().toLowerCase();
    const cleanedOtp = otp.trim();

    if (!trimmedEmail || !isValidEmail(trimmedEmail)) {
      setError("Please enter a valid email address.");
      return;
    }
    if (!/^\d{6}$/.test(cleanedOtp)) {
      setError("Enter the 6-digit numeric verification code sent to your email.");
      return;
    }

    setError(null);
    setInfoMessage(null);
    setSubmitting(true);

    try {
      await verifyEmailOtp({
        email: trimmedEmail,
        otp: cleanedOtp,
      });
      setVerifiedSuccess(true);
      setOtp("");
      setTimeout(() => {
        router.replace("/login?verified=1");
      }, 1000);
    } catch (err) {
      if (err instanceof ApiError) {
        setError(err.message);
      } else {
        setError("Unable to verify code right now. Please try again.");
      }
    } finally {
      setSubmitting(false);
    }
  }

  async function handleResend() {
    if (resending || cooldown > 0 || verifiedSuccess) return;

    const trimmedEmail = email.trim().toLowerCase();
    if (!trimmedEmail || !isValidEmail(trimmedEmail)) {
      setError("Enter your registered email address before resending a code.");
      setEditingEmail(true);
      return;
    }

    setError(null);
    setResending(true);

    try {
      const res = await resendVerificationOtp({ email: trimmedEmail });
      setInfoMessage(res.message);
      setCooldown(COOLDOWN_SECONDS);
    } catch (err) {
      if (err instanceof ApiError) {
        setError(err.message);
        if (err.status === 429 && err.code === "OTP_COOLDOWN") {
          setCooldown(COOLDOWN_SECONDS);
        }
      } else {
        setError("Unable to resend verification code right now.");
      }
    } finally {
      setResending(false);
    }
  }

  const displayEmail = email.trim().toLowerCase();

  return (
    <div className="mx-auto w-full max-w-md">
      <div className="rounded-lg border border-[#E4E7EC] bg-white p-6 sm:p-8">
        <div className="flex items-center gap-3">
          <span className="inline-flex h-10 w-10 shrink-0 items-center justify-center rounded-md border border-[#C5D7E5] bg-[#EEF4F8] text-[#285779]">
            <MailCheck className="h-5 w-5" aria-hidden="true" />
          </span>
          <div>
            <h1 className="text-xl font-semibold tracking-tight text-[#17212B]">
              Verify your email
            </h1>
            <p className="mt-0.5 text-xs text-[#667085]">
              Support Ticket Triage Copilot
            </p>
          </div>
        </div>

        <p className="mt-4 text-sm leading-relaxed text-[#667085]">
          {displayEmail && !editingEmail ? (
            <>
              We sent a six-digit verification code to{" "}
              <strong className="font-semibold text-[#17212B]">
                {maskEmail(displayEmail)}
              </strong>
              . Enter it below within 10 minutes to activate sign-in.{" "}
              <button
                type="button"
                onClick={() => setEditingEmail(true)}
                className="rounded font-medium text-[#285779] hover:text-[#1F4661] hover:underline focus:outline-none focus:ring-2 focus:ring-[#285779]"
              >
                Change email
              </button>
            </>
          ) : (
            "Enter your registered email address and the six-digit verification code sent to your inbox."
          )}
        </p>

        {verifiedSuccess && (
          <div
            role="status"
            className="mt-4 flex items-start gap-2.5 rounded-md border border-[#ABEFC6] bg-[#ECFDF3] p-3 text-xs text-[#067647]"
          >
            <CheckCircle2
              className="mt-0.5 h-4 w-4 shrink-0 text-[#067647]"
              aria-hidden="true"
            />
            <span>
              Email verified successfully. Redirecting you to sign in...
            </span>
          </div>
        )}

        {infoMessage && !verifiedSuccess && !error && (
          <div
            role="status"
            className="mt-4 flex items-start gap-2.5 rounded-md border border-[#C5D7E5] bg-[#EEF4F8] p-3 text-xs text-[#17212B]"
          >
            <MailCheck
              className="mt-0.5 h-4 w-4 shrink-0 text-[#285779]"
              aria-hidden="true"
            />
            <span>{infoMessage}</span>
          </div>
        )}

        {error && (
          <div
            role="alert"
            className="mt-4 flex items-start gap-2.5 rounded-md border border-[#FECDCA] bg-[#FEF3F2] p-3 text-xs text-[#B42318]"
          >
            <AlertCircle
              className="mt-0.5 h-4 w-4 shrink-0 text-[#B42318]"
              aria-hidden="true"
            />
            <span>{error}</span>
          </div>
        )}

        <form onSubmit={handleSubmit} className="mt-5 space-y-4" noValidate>
          {editingEmail && (
            <div>
              <label
                htmlFor="verify-email-input"
                className="block text-xs font-medium text-[#17212B]"
              >
                Email address
              </label>
              <input
                id="verify-email-input"
                name="email"
                type="email"
                autoComplete="email"
                required
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="agent@company.com"
                className="mt-1.5 block w-full rounded-md border border-[#E4E7EC] bg-white px-3.5 py-2 text-sm text-[#17212B] placeholder:text-[#667085] focus:border-[#285779] focus:outline-none focus:ring-2 focus:ring-[#285779]/20"
              />
            </div>
          )}

          <div>
            <label
              htmlFor="verify-otp-input"
              className="block text-xs font-medium text-[#17212B]"
            >
              6-digit verification code
            </label>
            <input
              id="verify-otp-input"
              name="otp"
              type="text"
              inputMode="numeric"
              autoComplete="one-time-code"
              pattern="\d{6}"
              maxLength={6}
              required
              disabled={submitting || verifiedSuccess}
              value={otp}
              onChange={(e) => handleOtpChange(e.target.value)}
              placeholder="000000"
              className="mt-1.5 block w-full rounded-md border border-[#E4E7EC] bg-white px-3.5 py-2.5 text-center font-mono text-2xl font-semibold tracking-[0.5em] text-[#17212B] placeholder:tracking-[0.5em] placeholder:text-[#D0D5DD] focus:border-[#285779] focus:outline-none focus:ring-2 focus:ring-[#285779]/20 disabled:bg-[#F7F8FA]"
            />
            <p className="mt-1 text-[11px] text-[#667085]">
              Digits only. Up to 5 attempts per code.
            </p>
          </div>

          <button
            type="submit"
            disabled={submitting || verifiedSuccess || otp.length !== 6}
            className="inline-flex w-full items-center justify-center gap-2 rounded-md bg-[#285779] px-4 py-2.5 text-sm font-semibold text-white transition-colors hover:bg-[#1F4661] focus:outline-none focus:ring-2 focus:ring-[#285779] focus:ring-offset-2 disabled:cursor-not-allowed disabled:opacity-60"
          >
            {submitting ? (
              <>
                <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
                <span>Verifying...</span>
              </>
            ) : (
              <span>Verify email</span>
            )}
          </button>
        </form>

        <div className="mt-5 flex flex-col gap-3 border-t border-[#E4E7EC] pt-4 sm:flex-row sm:items-center sm:justify-between">
          <button
            type="button"
            onClick={handleResend}
            disabled={resending || cooldown > 0 || verifiedSuccess}
            className="inline-flex items-center justify-center gap-1.5 rounded-md border border-[#E4E7EC] bg-white px-3 py-1.5 text-xs font-semibold text-[#17212B] hover:bg-[#F2F4F7] focus:outline-none focus:ring-2 focus:ring-[#285779] disabled:cursor-not-allowed disabled:opacity-60"
          >
            <RefreshCw
              className={`h-3.5 w-3.5 ${resending ? "animate-spin" : ""}`}
              aria-hidden="true"
            />
            {resending ? (
              <span>Sending...</span>
            ) : cooldown > 0 ? (
              <span className="tabular-nums">Resend code in {cooldown}s</span>
            ) : (
              <span>Resend code</span>
            )}
          </button>

          <Link
            href="/login"
            className="inline-flex items-center justify-center gap-1 rounded text-xs font-medium text-[#667085] hover:text-[#17212B] hover:underline focus:outline-none focus:ring-2 focus:ring-[#285779]"
          >
            <ArrowLeft className="h-3.5 w-3.5" aria-hidden="true" />
            <span>Back to sign in</span>
          </Link>
        </div>

        <p className="mt-3 text-center text-[11px] text-[#667085]">
          <Link
            href="/privacy"
            className="rounded font-medium text-[#285779] hover:text-[#1F4661] hover:underline focus:outline-none focus:ring-2 focus:ring-[#285779]"
          >
            Privacy Policy
          </Link>{" "}
          &middot;{" "}
          <Link
            href="/terms"
            className="rounded font-medium text-[#285779] hover:text-[#1F4661] hover:underline focus:outline-none focus:ring-2 focus:ring-[#285779]"
          >
            Terms and Conditions
          </Link>
        </p>
      </div>
    </div>
  );
}
