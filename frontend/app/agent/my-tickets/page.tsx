"use client";

import { MyTicketsQueue } from "@/components/agent/MyTicketsQueue";
import { ProtectedRoute } from "@/components/auth/ProtectedRoute";

export default function AgentMyTicketsPage() {
  return (
    <ProtectedRoute>
      <MyTicketsQueue />
    </ProtectedRoute>
  );
}
