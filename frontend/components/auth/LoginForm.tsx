"use client";

import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { FormEvent, useEffect, useState } from "react";
import {
  AlertCircle,
  CheckCircle2,
  Eye,
  EyeOff,
  Loader2,
  LogIn,
} from "lucide-react";
import { ApiError, loginUser } from "@/lib/api";
import { isValidEmail } from "@/lib/auth";
import { useAuth } from "./AuthProvider";

export function LoginForm() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const { status, user, setAuthenticatedUser } = useAuth();

  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [needsVerificationEmail, setNeedsVerificationEmail] = useState<
    string | null
  >(null);
  const [submitting, setSubmitting] = useState(false);

  const justRegistered = searchParams.get("registered") === "1";
  const justVerified = searchParams.get("verified") === "1";

  useEffect(() => {
    if (status === "authenticated" && user?.is_verified) {
      router.replace(user.role === "admin" ? "/admin" : "/dashboard");
    }
  }, [status, user, router]);

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (submitting) return;

    const trimmedEmail = email.trim().toLowerCase();
    if (!trimmedEmail || !isValidEmail(trimmedEmail)) {
      setError("Please enter a valid email address.");
      return;
    }
    if (!password) {
      setError("Please enter your password.");
      return;
    }

    setError(null);
    setNeedsVerificationEmail(null);
    setSubmitting(true);

    try {
      const response = await loginUser({
        email: trimmedEmail,
        password,
      });
      setAuthenticatedUser(response.user);
      router.replace(response.user.role === "admin" ? "/admin" : "/dashboard");
    } catch (err) {
      // Preserve the email on failed login, but never preserve the password.
      setPassword("");
      if (err instanceof ApiError) {
        setError(err.message);
        if (err.code === "EMAIL_NOT_VERIFIED") {
          setNeedsVerificationEmail(trimmedEmail);
        }
      } else {
        setError("Unable to sign in right now. Please try again.");
      }
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="mx-auto w-full max-w-md">
      <div className="rounded-lg border border-[#E4E7EC] bg-white p-6 sm:p-8">
        <div>
          <h1 className="text-xl font-semibold tracking-tight text-[#17212B]">
            Sign in to your workspace
          </h1>
          <p className="mt-1 text-sm text-[#667085]">
            Enter your verified email and password to access ticket triage and
            saved history.
          </p>
        </div>

        {(justRegistered || justVerified) && !error && (
          <div
            role="status"
            className="mt-4 flex items-start gap-2.5 rounded-md border border-[#ABEFC6] bg-[#ECFDF3] p-3 text-xs text-[#067647]"
          >
            <CheckCircle2
              className="mt-0.5 h-4 w-4 shrink-0 text-[#067647]"
              aria-hidden="true"
            />
            <span>
              {justVerified
                ? "Email verified successfully. Sign in with your email and password."
                : "Account created successfully. Sign in with your email and password."}
            </span>
          </div>
        )}

        {error && (
          <div
            role="alert"
            className="mt-4 space-y-2 rounded-md border border-[#FECDCA] bg-[#FEF3F2] p-3 text-xs text-[#B42318]"
          >
            <div className="flex items-start gap-2.5">
              <AlertCircle
                className="mt-0.5 h-4 w-4 shrink-0 text-[#B42318]"
                aria-hidden="true"
              />
              <span>{error}</span>
            </div>
            {needsVerificationEmail && (
              <div className="pl-6">
                <Link
                  href={`/verify-email?email=${encodeURIComponent(needsVerificationEmail)}&from=login`}
                  className="inline-flex items-center rounded font-semibold text-[#285779] hover:text-[#1F4661] hover:underline focus:outline-none focus:ring-2 focus:ring-[#285779]"
                >
                  Verify your email and resend code
                </Link>
              </div>
            )}
          </div>
        )}

        <form onSubmit={handleSubmit} className="mt-5 space-y-4" noValidate>
          <div>
            <label
              htmlFor="login-email"
              className="block text-xs font-medium text-[#17212B]"
            >
              Email address
            </label>
            <input
              id="login-email"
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

          <div>
            <label
              htmlFor="login-password"
              className="block text-xs font-medium text-[#17212B]"
            >
              Password
            </label>
            <div className="relative mt-1.5">
              <input
                id="login-password"
                name="password"
                type={showPassword ? "text" : "password"}
                autoComplete="current-password"
                required
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                placeholder="Enter your password"
                className="block w-full rounded-md border border-[#E4E7EC] bg-white py-2 pl-3.5 pr-10 text-sm text-[#17212B] placeholder:text-[#667085] focus:border-[#285779] focus:outline-none focus:ring-2 focus:ring-[#285779]/20"
              />
              <button
                type="button"
                onClick={() => setShowPassword((prev) => !prev)}
                aria-label={showPassword ? "Hide password" : "Show password"}
                className="absolute right-2.5 top-1/2 -translate-y-1/2 rounded p-1 text-[#667085] hover:text-[#17212B] focus:outline-none focus:ring-2 focus:ring-[#285779]"
              >
                {showPassword ? (
                  <EyeOff className="h-4 w-4" aria-hidden="true" />
                ) : (
                  <Eye className="h-4 w-4" aria-hidden="true" />
                )}
              </button>
            </div>
          </div>

          <button
            type="submit"
            disabled={submitting}
            className="inline-flex w-full items-center justify-center gap-2 rounded-md bg-[#285779] px-4 py-2.5 text-sm font-semibold text-white transition-colors hover:bg-[#1F4661] focus:outline-none focus:ring-2 focus:ring-[#285779] focus:ring-offset-2 disabled:cursor-not-allowed disabled:opacity-60"
          >
            {submitting ? (
              <>
                <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
                <span>Signing in...</span>
              </>
            ) : (
              <>
                <LogIn className="h-4 w-4" aria-hidden="true" />
                <span>Sign in</span>
              </>
            )}
          </button>
        </form>

        <p className="mt-5 text-center text-xs text-[#667085]">
          Need an account?{" "}
          <Link
            href="/register"
            className="rounded font-semibold text-[#285779] hover:text-[#1F4661] hover:underline focus:outline-none focus:ring-2 focus:ring-[#285779]"
          >
            Create an account
          </Link>
        </p>

        <p className="mt-3 text-center text-[11px] text-[#667085]">
          Review our{" "}
          <Link
            href="/privacy"
            className="rounded font-medium text-[#285779] hover:text-[#1F4661] hover:underline focus:outline-none focus:ring-2 focus:ring-[#285779]"
          >
            Privacy Policy
          </Link>{" "}
          and{" "}
          <Link
            href="/terms"
            className="rounded font-medium text-[#285779] hover:text-[#1F4661] hover:underline focus:outline-none focus:ring-2 focus:ring-[#285779]"
          >
            Terms and Conditions
          </Link>
          .
        </p>
      </div>
    </div>
  );
}
