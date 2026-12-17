"use client";

import { ProtectedRoute } from "@/components/auth/ProtectedRoute";
import { AdminKnowledgeBase } from "@/components/knowledge-base/AdminKnowledgeBase";

export default function AdminKnowledgeBasePage() {
  return (
    <ProtectedRoute allowedRoles={["admin"]}>
      <AdminKnowledgeBase />
    </ProtectedRoute>
  );
}
