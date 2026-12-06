"use client";

import { useCallback, useEffect, useState } from "react";
import { ProtectedRoute } from "@/components/auth/ProtectedRoute";
import { TicketHistoryList } from "@/components/ticket-history-list";
import { ApiError, fetchTicketHistory } from "@/lib/api";
import { TicketHistoryListResponse } from "@/lib/types";

export default function TicketHistoryPage() {
  return (
    <ProtectedRoute>
      <TicketHistoryContent />
    </ProtectedRoute>
  );
}

function TicketHistoryContent() {
  const [data, setData] = useState<TicketHistoryListResponse | null>(null);
  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState(10);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadHistory = useCallback(
    async (targetPage: number, targetPageSize: number) => {
      setLoading(true);
      setError(null);
      try {
        const res = await fetchTicketHistory(targetPage, targetPageSize);
        setData(res);
      } catch (err) {
        setError(
          err instanceof ApiError
            ? err.message
            : "Failed to load ticket history from the backend."
        );
      } finally {
        setLoading(false);
      }
    },
    []
  );

  useEffect(() => {
    void loadHistory(page, pageSize);
  }, [loadHistory, page, pageSize]);

  function handlePageSizeChange(nextSize: number) {
    setPageSize(nextSize);
    setPage(1);
  }

  return (
    <TicketHistoryList
      data={data}
      loading={loading}
      error={error}
      page={page}
      pageSize={pageSize}
      onPageChange={setPage}
      onPageSizeChange={handlePageSizeChange}
      onRetry={() => void loadHistory(page, pageSize)}
    />
  );
}
