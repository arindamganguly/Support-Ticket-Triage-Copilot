"use client";

import { AdminOverview } from "@/components/admin/AdminOverview";
import { ProtectedRoute } from "@/components/auth/ProtectedRoute";

export default function AdminDashboardPage() {
  return (
    <ProtectedRoute allowedRoles={["admin"]}>
      <AdminOverview />
    </ProtectedRoute>
  );
}
