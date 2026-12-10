"use client";

import { useEffect } from "react";
import { useRouter } from "next/navigation";
import { Loader2 } from "lucide-react";
import { useAuth } from "./AuthProvider";

export function ProtectedRoute({
  children,
  allowedRoles,
}: {
  children: React.ReactNode;
  allowedRoles?: Array<"admin" | "agent">;
}) {
  const router = useRouter();
  const { status, user } = useAuth();

  const isRoleAllowed =
    !allowedRoles || (user ? allowedRoles.includes(user.role) : false);

  useEffect(() => {
    if (status === "unauthenticated") {
      router.replace("/login");
    } else if (status === "authenticated" && user && !user.is_active) {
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

  if (status !== "authenticated" || !user || !user.is_active || !user.is_verified) {
    return (
      <div className="flex min-h-[50vh] items-center justify-center">
        <div className="rounded-lg border border-[#E4E7EC] bg-white px-6 py-5 text-center">
          <Loader2
            className="mx-auto h-6 w-6 animate-spin text-[#285779]"
            aria-hidden="true"
          />
          <p className="mt-2 text-sm text-[#667085]">
            Redirecting to sign in...
          </p>
        </div>
      </div>
    );
  }

  if (!isRoleAllowed) {
    return (
      <div className="flex min-h-[50vh] items-center justify-center px-4">
        <div className="max-w-md rounded-lg border border-[#FECDCA] bg-white p-6 text-center">
          <p className="text-xs font-semibold uppercase tracking-wide text-[#B42318]">
            403 Access Denied
          </p>
          <h2 className="mt-2 text-lg font-semibold text-[#17212B]">
            Administrator permission required
          </h2>
          <p className="mt-2 text-sm text-[#667085]">
            Your account has the <span className="font-medium text-[#17212B]">{user.role}</span>{" "}
            role and cannot access this page.
          </p>
          <div className="mt-5">
            <button
              type="button"
              onClick={() =>
                router.replace(user.role === "admin" ? "/admin" : "/dashboard")
              }
              className="inline-flex items-center justify-center rounded-md bg-[#285779] px-4 py-2 text-xs font-semibold text-white hover:bg-[#1F4661] focus:outline-none focus:ring-2 focus:ring-[#285779]"
            >
              Return to workspace
            </button>
          </div>
        </div>
      </div>
    );
  }

  return <>{children}</>;
}
