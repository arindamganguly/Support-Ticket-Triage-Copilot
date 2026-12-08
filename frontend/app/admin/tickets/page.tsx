"use client";

import { AdminTicketsList } from "@/components/admin/AdminTicketsList";
import { ProtectedRoute } from "@/components/auth/ProtectedRoute";

export default function AdminTicketsPage() {
  return (
    <ProtectedRoute allowedRoles={["admin"]}>
      <AdminTicketsList />
    </ProtectedRoute>
  );
}
