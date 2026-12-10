"use client";

import { useCallback, useEffect, useState } from "react";
import { ProtectedRoute } from "@/components/auth/ProtectedRoute";
import { TicketHistoryList } from "@/components/ticket-history-list";
import { ApiError, fetchTicketHistory } from "@/lib/api";
import { TicketHistoryListResponse, TicketStatus } from "@/lib/types";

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
  const [statusFilter, setStatusFilter] = useState<"all" | TicketStatus>("all");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadHistory = useCallback(
    async (
      targetPage: number,
      targetPageSize: number,
      targetStatus: "all" | TicketStatus
    ) => {
      setLoading(true);
      setError(null);
      try {
        const res = await fetchTicketHistory(
          targetPage,
          targetPageSize,
          targetStatus
        );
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
    void loadHistory(page, pageSize, statusFilter);
  }, [loadHistory, page, pageSize, statusFilter]);

  function handlePageSizeChange(nextSize: number) {
    setPageSize(nextSize);
    setPage(1);
  }

  function handleStatusFilterChange(nextStatus: "all" | TicketStatus) {
    setStatusFilter(nextStatus);
    setPage(1);
  }

  return (
    <TicketHistoryList
      data={data}
      loading={loading}
      error={error}
      page={page}
      pageSize={pageSize}
      statusFilter={statusFilter}
      onPageChange={setPage}
      onPageSizeChange={handlePageSizeChange}
      onStatusFilterChange={handleStatusFilterChange}
      onRetry={() => void loadHistory(page, pageSize, statusFilter)}
    />
  );
}
