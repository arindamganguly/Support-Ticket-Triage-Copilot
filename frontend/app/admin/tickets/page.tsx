"use client";

import { Suspense } from "react";
import { AdminTicketsList } from "@/components/admin/AdminTicketsList";
import { ProtectedRoute } from "@/components/auth/ProtectedRoute";

export default function AdminTicketsPage() {
  return (
    <ProtectedRoute allowedRoles={["admin"]}>
      <Suspense fallback={null}>
        <AdminTicketsList />
      </Suspense>
    </ProtectedRoute>
  );
}
