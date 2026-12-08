"use client";

import { UserManagementTable } from "@/components/admin/UserManagementTable";
import { ProtectedRoute } from "@/components/auth/ProtectedRoute";

export default function AdminUsersPage() {
  return (
    <ProtectedRoute allowedRoles={["admin"]}>
      <UserManagementTable />
    </ProtectedRoute>
  );
}
