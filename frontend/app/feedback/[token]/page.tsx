"use client";

import { useParams } from "next/navigation";
import { PublicFeedbackForm } from "@/components/feedback/PublicFeedbackForm";

export default function PublicFeedbackPage() {
  const params = useParams<{ token: string }>();
  const rawToken = params?.token;
  const token = Array.isArray(rawToken)
    ? decodeURIComponent(rawToken[0] || "")
    : rawToken
      ? decodeURIComponent(rawToken)
      : "";

  return <PublicFeedbackForm token={token} />;
}
