"use client";

import { AgentAnalyticsDashboard } from "@/components/analytics/AgentAnalyticsDashboard";
import { ProtectedRoute } from "@/components/auth/ProtectedRoute";

export default function AgentAnalyticsPage() {
  return (
    <ProtectedRoute>
      <AgentAnalyticsDashboard />
    </ProtectedRoute>
  );
}
