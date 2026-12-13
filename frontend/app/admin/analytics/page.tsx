"use client";

import { AdminAnalyticsDashboard } from "@/components/analytics/AdminAnalyticsDashboard";
import { ProtectedRoute } from "@/components/auth/ProtectedRoute";

export default function AdminAnalyticsPage() {
  return (
    <ProtectedRoute allowedRoles={["admin"]}>
      <AdminAnalyticsDashboard />
    </ProtectedRoute>
  );
}
