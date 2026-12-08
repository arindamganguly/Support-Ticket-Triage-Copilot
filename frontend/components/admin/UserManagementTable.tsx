"use client";

import Link from "next/link";
import { useCallback, useEffect, useMemo, useState } from "react";
import {
  ArrowLeft,
  ChevronLeft,
  ChevronRight,
  Loader2,
  RefreshCw,
  Search,
  Shield,
  ShieldOff,
  UserCheck,
  Users,
  UserX,
} from "lucide-react";
import { useAuth } from "@/components/auth/AuthProvider";
import { InlineAlert } from "@/components/ui/feedback";
import {
  ApiError,
  fetchAdminOverview,
  fetchAdminUsers,
  updateAdminUserRole,
  updateAdminUserStatus,
} from "@/lib/api";
import { AdminUserItem, AdminUsersListResponse, UserRole } from "@/lib/types";

type PendingAction =
  | {
      kind: "role";
      user: AdminUserItem;
      nextRole: UserRole;
    }
  | {
      kind: "status";
      user: AdminUserItem;
      nextIsActive: boolean;
    };

function formatDate(isoString: string): string {
  const date = new Date(isoString);
  if (Number.isNaN(date.getTime())) return isoString;
  return date.toLocaleString(undefined, {
    dateStyle: "medium",
    timeStyle: "short",
  });
}

export function UserManagementTable() {
  const { user: currentUser } = useAuth();
  const [data, setData] = useState<AdminUsersListResponse | null>(null);
  const [activeAdminCount, setActiveAdminCount] = useState<number | null>(null);
  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState(10);
  const [searchQuery, setSearchQuery] = useState("");
  const [roleFilter, setRoleFilter] = useState<"all" | UserRole>("all");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [successMessage, setSuccessMessage] = useState<string | null>(null);
  const [pendingAction, setPendingAction] = useState<PendingAction | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const loadUsers = useCallback(
    async (targetPage: number, targetPageSize: number) => {
      setLoading(true);
      setError(null);
      try {
        const [usersRes, overviewRes] = await Promise.all([
          fetchAdminUsers(targetPage, targetPageSize),
          fetchAdminOverview(),
        ]);
        setData(usersRes);
        setActiveAdminCount(overviewRes.admin_count);
      } catch (err) {
        setError(
          err instanceof ApiError
            ? err.message
            : "Failed to load user management list."
        );
      } finally {
        setLoading(false);
      }
    },
    []
  );

  useEffect(() => {
    void loadUsers(page, pageSize);
  }, [page, pageSize, loadUsers]);

  const visibleItems = useMemo(() => {
    const items = data?.items ?? [];
    const query = searchQuery.trim().toLowerCase();
    return items.filter((item) => {
      if (roleFilter !== "all" && item.role !== roleFilter) return false;
      if (
        query &&
        !item.name.toLowerCase().includes(query) &&
        !item.email.toLowerCase().includes(query)
      ) {
        return false;
      }
      return true;
    });
  }, [data, searchQuery, roleFilter]);

  async function handleConfirmAction() {
    if (!pendingAction || submitting) return;
    setSubmitting(true);
    setError(null);
    setSuccessMessage(null);

    try {
      const response =
        pendingAction.kind === "role"
          ? await updateAdminUserRole(
              pendingAction.user.id,
              pendingAction.nextRole
            )
          : await updateAdminUserStatus(
              pendingAction.user.id,
              pendingAction.nextIsActive
            );
      setSuccessMessage(response.message);
      setPendingAction(null);
      await loadUsers(page, pageSize);
    } catch (err) {
      setError(
        err instanceof ApiError
          ? err.message
          : "Unable to complete user update."
      );
      setPendingAction(null);
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-4 rounded-lg border border-[#E4E7EC] bg-white px-5 py-4">
        <div>
          <Link
            href="/admin"
            className="inline-flex items-center gap-1 text-xs font-medium text-[#285779] hover:text-[#1F4661] hover:underline"
          >
            <ArrowLeft className="h-3.5 w-3.5" aria-hidden="true" />
            <span>Back to Admin Dashboard</span>
          </Link>
          <h1 className="mt-2 text-xl font-semibold tracking-tight text-[#17212B]">
            User &amp; Role Management
          </h1>
          <p className="mt-1 text-sm text-[#667085]">
            Promote or demote user roles and activate or disable accounts.
            Protected guardrails block self-disable and removing the last active
            administrator.
          </p>
        </div>

        <button
          type="button"
          onClick={() => void loadUsers(page, pageSize)}
          disabled={loading}
          className="inline-flex items-center gap-1.5 rounded-md border border-[#E4E7EC] bg-white px-3 py-2 text-xs font-semibold text-[#17212B] hover:bg-[#F2F4F7] focus:outline-none focus:ring-2 focus:ring-[#285779] disabled:opacity-50"
        >
          <RefreshCw
            className={`h-3.5 w-3.5 ${loading ? "animate-spin" : ""}`}
            aria-hidden="true"
          />
          <span>Refresh</span>
        </button>
      </div>

      {successMessage && (
        <InlineAlert
          variant="success"
          message={successMessage}
          action={
            <button
              type="button"
              onClick={() => setSuccessMessage(null)}
              className="text-xs font-semibold text-[#067647] hover:underline"
            >
              Dismiss
            </button>
          }
        />
      )}

      {error && (
        <InlineAlert
          variant="error"
          message={error}
          action={
            <button
              type="button"
              onClick={() => void loadUsers(page, pageSize)}
              className="rounded-md border border-[#FECDCA] bg-white px-3 py-1 text-xs font-semibold text-[#B42318] hover:bg-[#FEF3F2]"
            >
              Retry
            </button>
          }
        />
      )}

      <div className="overflow-hidden rounded-lg border border-[#E4E7EC] bg-white">
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-[#E4E7EC] px-5 py-3">
          <div className="flex items-center gap-2 text-xs font-medium text-[#667085]">
            <Users className="h-4 w-4 text-[#667085]" aria-hidden="true" />
            <span className="tabular-nums">
              {data
                ? `${data.total} registered user${data.total === 1 ? "" : "s"}`
                : "Loading users..."}
            </span>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <div className="relative">
              <Search
                className="pointer-events-none absolute left-2.5 top-2 h-3.5 w-3.5 text-[#667085]"
                aria-hidden="true"
              />
              <input
                type="search"
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                placeholder="Filter name or email..."
                aria-label="Filter users"
                className="w-48 rounded-md border border-[#E4E7EC] bg-white py-1 pl-8 pr-2.5 text-xs text-[#17212B] placeholder:text-[#667085] focus:border-[#285779] focus:outline-none"
              />
            </div>

            <select
              aria-label="Filter by role"
              value={roleFilter}
              onChange={(e) =>
                setRoleFilter(e.target.value as "all" | UserRole)
              }
              className="rounded-md border border-[#E4E7EC] bg-white px-2 py-1 text-xs font-medium text-[#17212B] focus:border-[#285779] focus:outline-none"
            >
              <option value="all">All roles</option>
              <option value="admin">Admin</option>
              <option value="agent">Agent</option>
            </select>

            <label className="flex items-center gap-2 text-xs text-[#667085]">
              <span>Rows:</span>
              <select
                value={pageSize}
                onChange={(event) => {
                  setPage(1);
                  setPageSize(Number(event.target.value));
                }}
                className="rounded-md border border-[#E4E7EC] bg-white px-2 py-1 text-xs font-medium text-[#17212B] focus:border-[#285779] focus:outline-none"
              >
                <option value={10}>10</option>
                <option value={25}>25</option>
                <option value={50}>50</option>
              </select>
            </label>
          </div>
        </div>

        {loading && !data ? (
          <div className="flex min-h-[220px] items-center justify-center p-8">
            <div className="text-center">
              <Loader2
                className="mx-auto h-6 w-6 animate-spin text-[#285779]"
                aria-hidden="true"
              />
              <p className="mt-2 text-sm text-[#667085]">Loading users...</p>
            </div>
          </div>
        ) : data && data.items.length === 0 ? (
          <div className="p-8 text-center text-sm text-[#667085]">
            No user accounts found.
          </div>
        ) : visibleItems.length === 0 ? (
          <div className="p-8 text-center text-sm text-[#667085]">
            No users on this page match your search or role filter.
          </div>
        ) : data ? (
          <div className="overflow-x-auto">
            <table className="min-w-full divide-y divide-[#E4E7EC] text-left text-sm">
              <thead className="bg-[#F7F8FA] text-xs font-semibold uppercase tracking-wide text-[#667085]">
                <tr>
                  <th className="px-5 py-3">User</th>
                  <th className="px-4 py-3">Role</th>
                  <th className="px-4 py-3">Verification</th>
                  <th className="px-4 py-3">Status</th>
                  <th className="px-4 py-3">Joined</th>
                  <th className="px-5 py-3 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#E4E7EC] bg-white">
                {visibleItems.map((item) => {
                  const isSelf = currentUser?.id === item.id;
                  const isLastActiveAdmin =
                    item.role === "admin" &&
                    item.is_active &&
                    activeAdminCount !== null &&
                    activeAdminCount <= 1;
                  const nextRole: UserRole =
                    item.role === "admin" ? "agent" : "admin";
                  const disableRoleAction =
                    item.role === "admin" && isLastActiveAdmin;
                  const disableStatusAction =
                    (isSelf && item.is_active) ||
                    (item.is_active && isLastActiveAdmin);

                  return (
                    <tr key={item.id} className="hover:bg-[#F7F8FA]">
                      <td className="px-5 py-3.5">
                        <div className="flex items-center gap-2">
                          <span className="font-semibold text-[#17212B]">
                            {item.name}
                          </span>
                          {isSelf && (
                            <span className="rounded border border-[#C5D7E5] bg-[#EEF4F8] px-1.5 py-0.5 text-[10px] font-semibold uppercase text-[#1F4661]">
                              You
                            </span>
                          )}
                        </div>
                        <p className="text-xs text-[#667085]">{item.email}</p>
                      </td>

                      <td className="px-4 py-3.5">
                        <span
                          className={
                            item.role === "admin"
                              ? "inline-flex items-center gap-1 rounded border border-[#C5D7E5] bg-[#EEF4F8] px-2 py-0.5 text-xs font-semibold text-[#1F4661]"
                              : "inline-flex items-center gap-1 rounded border border-[#E4E7EC] bg-[#F7F8FA] px-2 py-0.5 text-xs font-semibold text-[#475467]"
                          }
                        >
                          {item.role === "admin" ? "Admin" : "Agent"}
                        </span>
                      </td>

                      <td className="px-4 py-3.5">
                        <span
                          className={
                            item.is_verified
                              ? "inline-flex items-center rounded border border-[#ABEFC6] bg-[#ECFDF3] px-2 py-0.5 text-xs font-medium text-[#067647]"
                              : "inline-flex items-center rounded border border-[#FEDF89] bg-[#FFFAEB] px-2 py-0.5 text-xs font-medium text-[#B54708]"
                          }
                        >
                          {item.is_verified ? "Verified" : "Unverified"}
                        </span>
                      </td>

                      <td className="px-4 py-3.5">
                        <span
                          className={
                            item.is_active
                              ? "inline-flex items-center rounded border border-[#ABEFC6] bg-[#ECFDF3] px-2 py-0.5 text-xs font-medium text-[#067647]"
                              : "inline-flex items-center rounded border border-[#FECDCA] bg-[#FEF3F2] px-2 py-0.5 text-xs font-medium text-[#B42318]"
                          }
                        >
                          {item.is_active ? "Active" : "Disabled"}
                        </span>
                      </td>

                      <td className="whitespace-nowrap px-4 py-3.5 text-xs tabular-nums text-[#667085]">
                        {formatDate(item.created_at)}
                      </td>

                      <td className="px-5 py-3.5">
                        <div className="flex flex-wrap items-center justify-end gap-2">
                          <button
                            type="button"
                            disabled={disableRoleAction || submitting}
                            title={
                              disableRoleAction
                                ? "Cannot demote the last remaining active Admin"
                                : item.role === "admin"
                                  ? "Demote to Agent"
                                  : "Promote to Admin"
                            }
                            onClick={() =>
                              setPendingAction({
                                kind: "role",
                                user: item,
                                nextRole,
                              })
                            }
                            className="inline-flex items-center gap-1 rounded-md border border-[#E4E7EC] bg-white px-2.5 py-1.5 text-xs font-semibold text-[#17212B] hover:bg-[#F2F4F7] focus:outline-none focus:ring-2 focus:ring-[#285779] disabled:cursor-not-allowed disabled:opacity-45"
                          >
                            {item.role === "admin" ? (
                              <>
                                <ShieldOff
                                  className="h-3.5 w-3.5 text-[#667085]"
                                  aria-hidden="true"
                                />
                                <span>Demote</span>
                              </>
                            ) : (
                              <>
                                <Shield
                                  className="h-3.5 w-3.5 text-[#285779]"
                                  aria-hidden="true"
                                />
                                <span>Make Admin</span>
                              </>
                            )}
                          </button>

                          <button
                            type="button"
                            disabled={disableStatusAction || submitting}
                            title={
                              isSelf && item.is_active
                                ? "You cannot disable your own signed-in account"
                                : disableStatusAction
                                  ? "Cannot disable the last remaining active Admin"
                                  : item.is_active
                                    ? "Disable account"
                                    : "Activate account"
                            }
                            onClick={() =>
                              setPendingAction({
                                kind: "status",
                                user: item,
                                nextIsActive: !item.is_active,
                              })
                            }
                            className={
                              item.is_active
                                ? "inline-flex items-center gap-1 rounded-md border border-[#FECDCA] bg-[#FEF3F2] px-2.5 py-1.5 text-xs font-semibold text-[#B42318] hover:bg-[#FEE4E2] focus:outline-none focus:ring-2 focus:ring-[#B42318] disabled:cursor-not-allowed disabled:opacity-45"
                                : "inline-flex items-center gap-1 rounded-md border border-[#ABEFC6] bg-[#ECFDF3] px-2.5 py-1.5 text-xs font-semibold text-[#067647] hover:bg-[#D1FADF] focus:outline-none focus:ring-2 focus:ring-[#067647] disabled:cursor-not-allowed disabled:opacity-45"
                            }
                          >
                            {item.is_active ? (
                              <>
                                <UserX className="h-3.5 w-3.5" aria-hidden="true" />
                                <span>Disable</span>
                              </>
                            ) : (
                              <>
                                <UserCheck
                                  className="h-3.5 w-3.5"
                                  aria-hidden="true"
                                />
                                <span>Activate</span>
                              </>
                            )}
                          </button>
                        </div>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        ) : null}

        {data && data.total_pages > 0 && (
          <div className="flex flex-wrap items-center justify-between gap-3 border-t border-[#E4E7EC] bg-[#F7F8FA] px-5 py-3 text-xs text-[#667085]">
            <span>
              Page <strong className="tabular-nums text-[#17212B]">{data.page}</strong> of{" "}
              <strong className="tabular-nums text-[#17212B]">{data.total_pages}</strong>
            </span>
            <div className="flex items-center gap-2">
              <button
                type="button"
                disabled={page <= 1 || loading}
                onClick={() => setPage((prev) => Math.max(1, prev - 1))}
                className="inline-flex items-center gap-1 rounded-md border border-[#E4E7EC] bg-white px-2.5 py-1 font-semibold text-[#17212B] hover:bg-[#F2F4F7] disabled:cursor-not-allowed disabled:opacity-50"
              >
                <ChevronLeft className="h-3.5 w-3.5" aria-hidden="true" />
                <span>Previous</span>
              </button>
              <button
                type="button"
                disabled={page >= data.total_pages || loading}
                onClick={() =>
                  setPage((prev) => Math.min(data.total_pages, prev + 1))
                }
                className="inline-flex items-center gap-1 rounded-md border border-[#E4E7EC] bg-white px-2.5 py-1 font-semibold text-[#17212B] hover:bg-[#F2F4F7] disabled:cursor-not-allowed disabled:opacity-50"
              >
                <span>Next</span>
                <ChevronRight className="h-3.5 w-3.5" aria-hidden="true" />
              </button>
            </div>
          </div>
        )}
      </div>

      {pendingAction && (
        <div
          role="dialog"
          aria-modal="true"
          aria-labelledby="confirm-admin-action-title"
          className="fixed inset-0 z-50 flex items-center justify-center bg-[#17212B]/40 px-4"
        >
          <div className="w-full max-w-md rounded-lg border border-[#E4E7EC] bg-white p-6 shadow-lg">
            <h2
              id="confirm-admin-action-title"
              className="text-base font-semibold text-[#17212B]"
            >
              {pendingAction.kind === "role"
                ? `Change role for ${pendingAction.user.name}?`
                : pendingAction.nextIsActive
                  ? `Activate ${pendingAction.user.name}?`
                  : `Disable ${pendingAction.user.name}?`}
            </h2>
            <p className="mt-2 text-sm text-[#667085]">
              {pendingAction.kind === "role" ? (
                <>
                  Update <strong className="text-[#17212B]">{pendingAction.user.email}</strong> from{" "}
                  <strong className="uppercase text-[#17212B]">{pendingAction.user.role}</strong>{" "}
                  to{" "}
                  <strong className="uppercase text-[#17212B]">{pendingAction.nextRole}</strong>
                  . This immediately updates their server-side permissions.
                </>
              ) : pendingAction.nextIsActive ? (
                <>
                  Re-enable <strong className="text-[#17212B]">{pendingAction.user.email}</strong> so
                  they can sign in and access their workspace again.
                </>
              ) : (
                <>
                  Disable <strong className="text-[#17212B]">{pendingAction.user.email}</strong>. They
                  will immediately be blocked from signing in and accessing any
                  API routes.
                </>
              )}
            </p>
            <div className="mt-5 flex items-center justify-end gap-2">
              <button
                type="button"
                disabled={submitting}
                onClick={() => setPendingAction(null)}
                className="rounded-md border border-[#E4E7EC] bg-white px-3.5 py-2 text-xs font-semibold text-[#17212B] hover:bg-[#F2F4F7] disabled:opacity-50"
              >
                Cancel
              </button>
              <button
                type="button"
                disabled={submitting}
                onClick={() => void handleConfirmAction()}
                className={
                  pendingAction.kind === "status" && !pendingAction.nextIsActive
                    ? "inline-flex items-center gap-1.5 rounded-md bg-[#B42318] px-3.5 py-2 text-xs font-semibold text-white hover:bg-[#912018] disabled:opacity-50"
                    : "inline-flex items-center gap-1.5 rounded-md bg-[#285779] px-3.5 py-2 text-xs font-semibold text-white hover:bg-[#1F4661] disabled:opacity-50"
                }
              >
                {submitting && (
                  <Loader2
                    className="h-3.5 w-3.5 animate-spin"
                    aria-hidden="true"
                  />
                )}
                <span>Confirm</span>
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
