import { Suspense } from "react";
import { LoginForm } from "@/components/auth/LoginForm";

export default function LoginPage() {
  return (
    <div className="py-6 sm:py-10">
      <Suspense
        fallback={
          <div className="mx-auto w-full max-w-md rounded-xl border border-slate-200 bg-white p-8 text-center text-sm text-slate-600 shadow-xs">
            Loading sign-in form…
          </div>
        }
      >
        <LoginForm />
      </Suspense>
    </div>
  );
}
