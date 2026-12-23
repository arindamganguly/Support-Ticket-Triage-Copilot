import type { Metadata } from "next";

export const metadata: Metadata = {
  title: "Rate Your Support Experience | Support Ticket Triage Copilot",
  description: "Share feedback on your resolved support experience.",
  referrer: "no-referrer",
};

export default function PublicFeedbackLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return <>{children}</>;
}
