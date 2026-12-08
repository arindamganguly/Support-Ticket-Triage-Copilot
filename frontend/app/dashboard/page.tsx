"use client";

import { AgentWorkspace } from "@/components/agent/AgentWorkspace";
import { ProtectedRoute } from "@/components/auth/ProtectedRoute";

export default function DashboardPage() {
  return (
    <ProtectedRoute>
      <AgentWorkspace />
    </ProtectedRoute>
  );
}
