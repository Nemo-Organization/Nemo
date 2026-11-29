import type { SessionRole } from "@/lib/api/session";

// App route paths (pass to Link from @/i18n/navigation).
export const ROUTES = {
  home: "/",
  signIn: "/sign-in",
  transfer: "/transfer",
  operator: "/operator",
} as const;

export const roleHomeRoute = (role: SessionRole) =>
  role === "OPERATOR" ? ROUTES.operator : ROUTES.transfer;

export const operatorReportRoute = (reportId: string) =>
  `/operator/reports/${reportId}`;

export const operatorHoldRoute = (holdId: string) =>
  `/operator/holds/${holdId}`;
