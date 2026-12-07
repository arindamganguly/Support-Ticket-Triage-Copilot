"use client";

import { useEffect } from "react";
import { useRouter } from "next/navigation";
import { Loader2 } from "lucide-react";
import { useAuth } from "./AuthProvider";

export function ProtectedRoute({ children }: { children: React.ReactNode }) {
  const router = useRouter();
  const { status, user } = useAuth();

  useEffect(() => {
    if (status === "unauthenticated") {
      router.replace("/login");
    } else if (status === "authenticated" && user && !user.is_verified) {
      router.replace(
        `/verify-email?email=${encodeURIComponent(user.email)}&from=login`
      );
    }
  }, [status, user, router]);

  if (status === "loading") {
    return (
      <div className="flex min-h-[50vh] items-center justify-center">
        <div className="rounded-xl border border-slate-200 bg-white px-6 py-5 text-center shadow-xs">
          <Loader2
            className="mx-auto h-6 w-6 animate-spin text-blue-600"
            aria-hidden="true"
          />
          <p className="mt-2 text-sm text-slate-600">
            Verifying your session…
          </p>
        </div>
      </div>
    );
  }

  if (status !== "authenticated" || !user || !user.is_verified) {
    return (
      <div className="flex min-h-[50vh] items-center justify-center">
        <div className="rounded-xl border border-slate-200 bg-white px-6 py-5 text-center shadow-xs">
          <Loader2
            className="mx-auto h-6 w-6 animate-spin text-blue-600"
            aria-hidden="true"
          />
          <p className="mt-2 text-sm text-slate-600">
            Redirecting to sign in…
          </p>
        </div>
      </div>
    );
  }

  return <>{children}</>;
}
