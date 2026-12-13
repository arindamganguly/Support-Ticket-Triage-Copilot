"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { FormEvent, useEffect, useState } from "react";
import { AlertCircle, Eye, EyeOff, Loader2, UserPlus } from "lucide-react";
import { ApiError, registerUser } from "@/lib/api";
import { isValidEmail } from "@/lib/auth";
import { useAuth } from "./AuthProvider";

const MIN_PASSWORD_LENGTH = 8;
const MAX_PASSWORD_LENGTH = 128;

export function RegisterForm() {
  const router = useRouter();
  const { status, user } = useAuth();

  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [showConfirmPassword, setShowConfirmPassword] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  useEffect(() => {
    if (status === "authenticated" && user?.is_verified) {
      router.replace(user.role === "admin" ? "/admin" : "/dashboard");
    }
  }, [status, user, router]);

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (submitting) return;

    const trimmedName = name.trim();
    const trimmedEmail = email.trim().toLowerCase();

    if (!trimmedName) {
      setError("Full name is required.");
      return;
    }
    if (trimmedName.length > 100) {
      setError("Full name must be 100 characters or fewer.");
      return;
    }
    if (!trimmedEmail || !isValidEmail(trimmedEmail)) {
      setError("Please enter a valid email address.");
      return;
    }
    if (password.length < MIN_PASSWORD_LENGTH) {
      setError(
        `Password must be at least ${MIN_PASSWORD_LENGTH} characters long.`
      );
      return;
    }
    if (password.length > MAX_PASSWORD_LENGTH) {
      setError(
        `Password must be ${MAX_PASSWORD_LENGTH} characters or fewer.`
      );
      return;
    }
    if (!password.trim()) {
      setError("Password cannot be blank spaces.");
      return;
    }
    if (password !== confirmPassword) {
      setError("Passwords do not match.");
      return;
    }

    setError(null);
    setSubmitting(true);

    try {
      const response = await registerUser({
        name: trimmedName,
        email: trimmedEmail,
        password,
      });
      setPassword("");
      setConfirmPassword("");
      const sentFlag = response.email_sent ? "1" : "0";
      router.push(
        `/verify-email?email=${encodeURIComponent(response.email)}&sent=${sentFlag}`
      );
    } catch (err) {
      if (err instanceof ApiError) {
        setError(err.message);
      } else {
        setError("Unable to create your account right now. Please try again.");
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
            Create your agent account
          </h1>
          <p className="mt-1 text-sm text-[#667085]">
            Register to verify your email and start triaging support tickets.
          </p>
        </div>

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
          <div>
            <label
              htmlFor="register-name"
              className="block text-xs font-medium text-[#17212B]"
            >
              Full name
            </label>
            <input
              id="register-name"
              name="name"
              type="text"
              autoComplete="name"
              required
              maxLength={100}
              value={name}
              onChange={(e) => setName(e.target.value)}
              placeholder="Alex Morgan"
              className="mt-1.5 block w-full rounded-md border border-[#E4E7EC] bg-white px-3.5 py-2 text-sm text-[#17212B] placeholder:text-[#667085] focus:border-[#285779] focus:outline-none focus:ring-2 focus:ring-[#285779]/20"
            />
          </div>

          <div>
            <label
              htmlFor="register-email"
              className="block text-xs font-medium text-[#17212B]"
            >
              Email address
            </label>
            <input
              id="register-email"
              name="email"
              type="email"
              autoComplete="email"
              required
              maxLength={255}
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="agent@company.com"
              className="mt-1.5 block w-full rounded-md border border-[#E4E7EC] bg-white px-3.5 py-2 text-sm text-[#17212B] placeholder:text-[#667085] focus:border-[#285779] focus:outline-none focus:ring-2 focus:ring-[#285779]/20"
            />
          </div>

          <div>
            <label
              htmlFor="register-password"
              className="block text-xs font-medium text-[#17212B]"
            >
              Password
            </label>
            <div className="relative mt-1.5">
              <input
                id="register-password"
                name="password"
                type={showPassword ? "text" : "password"}
                autoComplete="new-password"
                required
                minLength={MIN_PASSWORD_LENGTH}
                maxLength={MAX_PASSWORD_LENGTH}
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                placeholder="At least 8 characters"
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
            <p className="mt-1 text-[11px] text-[#667085]">
              Minimum 8 characters (maximum 128).
            </p>
          </div>

          <div>
            <label
              htmlFor="register-confirm-password"
              className="block text-xs font-medium text-[#17212B]"
            >
              Confirm password
            </label>
            <div className="relative mt-1.5">
              <input
                id="register-confirm-password"
                name="confirm_password"
                type={showConfirmPassword ? "text" : "password"}
                autoComplete="new-password"
                required
                value={confirmPassword}
                onChange={(e) => setConfirmPassword(e.target.value)}
                placeholder="Re-enter your password"
                className="block w-full rounded-md border border-[#E4E7EC] bg-white py-2 pl-3.5 pr-10 text-sm text-[#17212B] placeholder:text-[#667085] focus:border-[#285779] focus:outline-none focus:ring-2 focus:ring-[#285779]/20"
              />
              <button
                type="button"
                onClick={() => setShowConfirmPassword((prev) => !prev)}
                aria-label={
                  showConfirmPassword
                    ? "Hide confirm password"
                    : "Show confirm password"
                }
                className="absolute right-2.5 top-1/2 -translate-y-1/2 rounded p-1 text-[#667085] hover:text-[#17212B] focus:outline-none focus:ring-2 focus:ring-[#285779]"
              >
                {showConfirmPassword ? (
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
                <span>Creating account...</span>
              </>
            ) : (
              <>
                <UserPlus className="h-4 w-4" aria-hidden="true" />
                <span>Create account</span>
              </>
            )}
          </button>

          <p className="text-center text-[11px] leading-relaxed text-[#667085]">
            By creating an account, you acknowledge our{" "}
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
        </form>

        <p className="mt-5 text-center text-xs text-[#667085]">
          Already have an account?{" "}
          <Link
            href="/login"
            className="rounded font-semibold text-[#285779] hover:text-[#1F4661] hover:underline focus:outline-none focus:ring-2 focus:ring-[#285779]"
          >
            Sign in
          </Link>
        </p>
      </div>
    </div>
  );
}
