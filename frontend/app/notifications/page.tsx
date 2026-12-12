"use client";

import { ProtectedRoute } from "@/components/auth/ProtectedRoute";
import { NotificationList } from "@/components/notifications/NotificationList";

export default function NotificationsPage() {
  return (
    <ProtectedRoute>
      <div className="space-y-5">
        <div>
          <h1 className="text-xl font-semibold tracking-tight text-[#17212b]">
            Notifications
          </h1>
          <p className="mt-1 text-sm text-[#667085]">
            In-app SLA risk warnings and breach notifications scoped to your role and assigned tickets.
          </p>
        </div>

        <NotificationList />
      </div>
    </ProtectedRoute>
  );
}
