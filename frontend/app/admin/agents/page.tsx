"use client";

import { ProtectedRoute } from "@/components/auth/ProtectedRoute";
import { AgentWorkloadTable } from "@/components/workload/AgentWorkloadTable";

export default function AdminAgentsPage() {
  return (
    <ProtectedRoute allowedRoles={["admin"]}>
      <AgentWorkloadTable />
    </ProtectedRoute>
  );
}
