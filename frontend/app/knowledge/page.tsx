"use client";

import { ProtectedRoute } from "@/components/auth/ProtectedRoute";
import { KnowledgeSearchView } from "@/components/knowledge-base/KnowledgeSearchView";

export default function KnowledgeSearchPage() {
  return (
    <ProtectedRoute>
      <KnowledgeSearchView />
    </ProtectedRoute>
  );
}
