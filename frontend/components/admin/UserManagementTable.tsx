"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import {
  AlertCircle,
  ArrowLeft,
  CheckCircle2,
  ChevronLeft,
  ChevronRight,
  Loader2,
  RefreshCw,
  Shield,
  ShieldOff,
  UserCheck,
  Users,
  UserX,
} from "lucide-react";
import { useAuth } from "@/components/auth/AuthProvider";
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

  async function handleConfirmAction() {
    if (!pendingAction || submitting) return;
    setSubmitting(true);
    setError(null);
    setSuccessMessage(null);

    try {
      const response =
        pendingAction.kind === "role"
          ? await updateAdminUserRole(pendingAction.user.id, pendingAction.nextRole)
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
      <div className="flex flex-wrap items-center justify-between gap-4 rounded-xl border border-slate-200 bg-white px-5 py-4 shadow-xs">
        <div>
          <Link
            href="/admin"
            className="inline-flex items-center gap-1 text-xs font-medium text-blue-600 hover:text-blue-700 hover:underline"
          >
            <ArrowLeft className="h-3.5 w-3.5" aria-hidden="true" />
            <span>Back to Admin Dashboard</span>
          </Link>
          <h1 className="mt-2 text-xl font-bold tracking-tight text-slate-900">
            User & Role Management
          </h1>
          <p className="mt-1 text-sm text-slate-600">
            Promote or demote user roles and activate or deactivate accounts.
            Protected guardrails prevent self-lockout and removing the last
            active administrator.
          </p>
        </div>

        <button
          type="button"
          onClick={() => void loadUsers(page, pageSize)}
          disabled={loading}
          className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50 focus:outline-none focus:ring-2 focus:ring-blue-600 disabled:opacity-50"
        >
          <RefreshCw
            className={`h-3.5 w-3.5 ${loading ? "animate-spin" : ""}`}
            aria-hidden="true"
          />
          <span>Refresh</span>
        </button>
      </div>

      {successMessage && (
        <div
          role="status"
          className="flex items-center justify-between gap-3 rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm text-emerald-800"
        >
          <div className="flex items-center gap-2">
            <CheckCircle2 className="h-4 w-4 shrink-0" aria-hidden="true" />
            <span>{successMessage}</span>
          </div>
          <button
            type="button"
            onClick={() => setSuccessMessage(null)}
            className="text-xs font-semibold text-emerald-700 hover:underline"
          >
            Dismiss
          </button>
        </div>
      )}

      {error && (
        <div
          role="alert"
          className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700"
        >
          <div className="flex items-center gap-2">
            <AlertCircle className="h-4 w-4 shrink-0" aria-hidden="true" />
            <span>{error}</span>
          </div>
          <button
            type="button"
            onClick={() => void loadUsers(page, pageSize)}
            className="rounded-lg border border-red-300 bg-white px-3 py-1 text-xs font-semibold text-red-700 hover:bg-red-100"
          >
            Retry
          </button>
        </div>
      )}

      <div className="overflow-hidden rounded-xl border border-slate-200 bg-white shadow-xs">
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-200 px-5 py-3">
          <div className="flex items-center gap-2 text-xs font-medium text-slate-600">
            <Users className="h-4 w-4 text-slate-500" aria-hidden="true" />
            <span>
              {data
                ? `${data.total} registered user${data.total === 1 ? "" : "s"}`
                : "Loading users…"}
            </span>
          </div>

          <label className="flex items-center gap-2 text-xs text-slate-600">
            <span>Rows:</span>
            <select
              value={pageSize}
              onChange={(event) => {
                setPage(1);
                setPageSize(Number(event.target.value));
              }}
              className="rounded-lg border border-slate-300 bg-white px-2 py-1 text-xs font-medium text-slate-700 focus:border-blue-600 focus:outline-none"
            >
              <option value={10}>10</option>
              <option value={25}>25</option>
              <option value={50}>50</option>
            </select>
          </label>
        </div>

        {loading && !data ? (
          <div className="flex min-h-[220px] items-center justify-center p-8">
            <div className="text-center">
              <Loader2
                className="mx-auto h-6 w-6 animate-spin text-blue-600"
                aria-hidden="true"
              />
              <p className="mt-2 text-sm text-slate-600">Loading users…</p>
            </div>
          </div>
        ) : data && data.items.length === 0 ? (
          <div className="p-8 text-center text-sm text-slate-600">
            No user accounts found.
          </div>
        ) : data ? (
          <div className="overflow-x-auto">
            <table className="min-w-full divide-y divide-slate-200 text-left text-sm">
              <thead className="bg-slate-50 text-xs font-semibold uppercase tracking-wide text-slate-500">
                <tr>
                  <th className="px-5 py-3">User</th>
                  <th className="px-4 py-3">Role</th>
                  <th className="px-4 py-3">Verification</th>
                  <th className="px-4 py-3">Status</th>
                  <th className="px-4 py-3">Joined</th>
                  <th className="px-5 py-3 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {data.items.map((item) => {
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
                    <tr key={item.id} className="hover:bg-slate-50/70">
                      <td className="px-5 py-3.5">
                        <div className="flex items-center gap-2">
                          <span className="font-semibold text-slate-900">
                            {item.name}
                          </span>
                          {isSelf && (
                            <span className="rounded-full bg-blue-50 px-2 py-0.5 text-[10px] font-semibold text-blue-700">
                              You
                            </span>
                          )}
                        </div>
                        <p className="text-xs text-slate-500">{item.email}</p>
                      </td>

                      <td className="px-4 py-3.5">
                        <span
                          className={
                            item.role === "admin"
                              ? "inline-flex items-center gap-1 rounded-full bg-indigo-100 px-2.5 py-0.5 text-xs font-semibold text-indigo-800"
                              : "inline-flex items-center gap-1 rounded-full bg-slate-100 px-2.5 py-0.5 text-xs font-semibold text-slate-700"
                          }
                        >
                          {item.role === "admin" ? "Admin" : "Agent"}
                        </span>
                      </td>

                      <td className="px-4 py-3.5">
                        <span
                          className={
                            item.is_verified
                              ? "inline-flex items-center rounded-full bg-emerald-50 px-2.5 py-0.5 text-xs font-medium text-emerald-700"
                              : "inline-flex items-center rounded-full bg-amber-50 px-2.5 py-0.5 text-xs font-medium text-amber-700"
                          }
                        >
                          {item.is_verified ? "Verified" : "Unverified"}
                        </span>
                      </td>

                      <td className="px-4 py-3.5">
                        <span
                          className={
                            item.is_active
                              ? "inline-flex items-center rounded-full bg-emerald-50 px-2.5 py-0.5 text-xs font-medium text-emerald-700"
                              : "inline-flex items-center rounded-full bg-red-50 px-2.5 py-0.5 text-xs font-medium text-red-700"
                          }
                        >
                          {item.is_active ? "Active" : "Disabled"}
                        </span>
                      </td>

                      <td className="whitespace-nowrap px-4 py-3.5 text-xs text-slate-600">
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
                            className="inline-flex items-center gap-1 rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-50 focus:outline-none focus:ring-2 focus:ring-blue-600 disabled:cursor-not-allowed disabled:opacity-45"
                          >
                            {item.role === "admin" ? (
                              <>
                                <ShieldOff
                                  className="h-3.5 w-3.5 text-slate-500"
                                  aria-hidden="true"
                                />
                                <span>Demote</span>
                              </>
                            ) : (
                              <>
                                <Shield
                                  className="h-3.5 w-3.5 text-indigo-600"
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
                                ? "inline-flex items-center gap-1 rounded-lg border border-red-200 bg-red-50 px-2.5 py-1.5 text-xs font-semibold text-red-700 hover:bg-red-100 focus:outline-none focus:ring-2 focus:ring-red-600 disabled:cursor-not-allowed disabled:opacity-45"
                                : "inline-flex items-center gap-1 rounded-lg border border-emerald-200 bg-emerald-50 px-2.5 py-1.5 text-xs font-semibold text-emerald-700 hover:bg-emerald-100 focus:outline-none focus:ring-2 focus:ring-emerald-600 disabled:cursor-not-allowed disabled:opacity-45"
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
          <div className="flex flex-wrap items-center justify-between gap-3 border-t border-slate-200 bg-slate-50 px-5 py-3 text-xs text-slate-600">
            <span>
              Page <strong className="text-slate-900">{data.page}</strong> of{" "}
              <strong className="text-slate-900">{data.total_pages}</strong>
            </span>
            <div className="flex items-center gap-2">
              <button
                type="button"
                disabled={page <= 1 || loading}
                onClick={() => setPage((prev) => Math.max(1, prev - 1))}
                className="inline-flex items-center gap-1 rounded-lg border border-slate-300 bg-white px-2.5 py-1 font-semibold text-slate-700 hover:bg-slate-50 disabled:cursor-not-allowed disabled:opacity-50"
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
                className="inline-flex items-center gap-1 rounded-lg border border-slate-300 bg-white px-2.5 py-1 font-semibold text-slate-700 hover:bg-slate-50 disabled:cursor-not-allowed disabled:opacity-50"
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
          className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/40 px-4"
        >
          <div className="w-full max-w-md rounded-xl border border-slate-200 bg-white p-6 shadow-lg">
            <h2
              id="confirm-admin-action-title"
              className="text-base font-bold text-slate-900"
            >
              {pendingAction.kind === "role"
                ? `Change role for ${pendingAction.user.name}?`
                : pendingAction.nextIsActive
                  ? `Activate ${pendingAction.user.name}?`
                  : `Disable ${pendingAction.user.name}?`}
            </h2>
            <p className="mt-2 text-sm text-slate-600">
              {pendingAction.kind === "role" ? (
                <>
                  Update <strong>{pendingAction.user.email}</strong> from{" "}
                  <strong className="uppercase">{pendingAction.user.role}</strong>{" "}
                  to{" "}
                  <strong className="uppercase">{pendingAction.nextRole}</strong>
                  . This immediately updates their server-side permissions.
                </>
              ) : pendingAction.nextIsActive ? (
                <>
                  Re-enable <strong>{pendingAction.user.email}</strong> so they
                  can sign in and access their workspace again.
                </>
              ) : (
                <>
                  Disable <strong>{pendingAction.user.email}</strong>. They will
                  immediately be blocked from signing in and accessing any API
                  routes.
                </>
              )}
            </p>
            <div className="mt-5 flex items-center justify-end gap-2">
              <button
                type="button"
                disabled={submitting}
                onClick={() => setPendingAction(null)}
                className="rounded-lg border border-slate-300 bg-white px-3.5 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50 disabled:opacity-50"
              >
                Cancel
              </button>
              <button
                type="button"
                disabled={submitting}
                onClick={() => void handleConfirmAction()}
                className={
                  pendingAction.kind === "status" && !pendingAction.nextIsActive
                    ? "inline-flex items-center gap-1.5 rounded-lg bg-red-600 px-3.5 py-2 text-xs font-semibold text-white hover:bg-red-700 disabled:opacity-50"
                    : "inline-flex items-center gap-1.5 rounded-lg bg-blue-600 px-3.5 py-2 text-xs font-semibold text-white hover:bg-blue-700 disabled:opacity-50"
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
