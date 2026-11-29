"use client";

import { useQuery } from "@tanstack/react-query";

import { paginatedKey, type PaginationParams } from "@/lib/api/client";
import {
  getOpsHold,
  getOpsReport,
  listOpsAuditEvents,
  listOpsHolds,
  listOpsReports,
  listOpsRestrictions,
  previewOpsNotice,
  traceOpsReport,
} from "../services";

export const operatorQueryKeys = {
  all: ["operator"] as const,
  reports: (params?: PaginationParams) =>
    paginatedKey(["operator", "reports"] as const, params),
  report: (id: string) => ["operator", "report", id] as const,
  trace: (id: string) => ["operator", "trace", id] as const,
  holds: (params?: PaginationParams) =>
    paginatedKey(["operator", "holds"] as const, params),
  hold: (id: string) => ["operator", "hold", id] as const,
  restrictions: (params?: PaginationParams & { recipient_account_id?: string }) =>
    paginatedKey(["operator", "restrictions"] as const, params),
  noticePreview: (reportId: string, batchId: string) =>
    ["operator", "noticePreview", reportId, batchId] as const,
  auditEvents: (params?: PaginationParams) =>
    paginatedKey(["operator", "auditEvents"] as const, params),
};

export function useOpsReportsQuery(params?: PaginationParams, enabled = true) {
  return useQuery({
    queryKey: operatorQueryKeys.reports(params),
    queryFn: () => listOpsReports(params),
    enabled,
  });
}

export function useOpsReportQuery(reportId: string | null) {
  return useQuery({
    queryKey: operatorQueryKeys.report(reportId ?? ""),
    queryFn: () => getOpsReport(reportId!),
    enabled: Boolean(reportId),
  });
}

export function useOpsReportTraceQuery(reportId: string | null) {
  return useQuery({
    queryKey: operatorQueryKeys.trace(reportId ?? ""),
    queryFn: () => traceOpsReport(reportId!),
    enabled: Boolean(reportId),
  });
}

export function useOpsHoldsQuery(params?: PaginationParams, enabled = true) {
  return useQuery({
    queryKey: operatorQueryKeys.holds(params),
    queryFn: () => listOpsHolds(params),
    enabled,
  });
}

export function useOpsHoldQuery(transferId: string | null) {
  return useQuery({
    queryKey: operatorQueryKeys.hold(transferId ?? ""),
    queryFn: () => getOpsHold(transferId!),
    enabled: Boolean(transferId),
  });
}

export function useOpsRestrictionsQuery(
  params?: PaginationParams & { recipient_account_id?: string },
  enabled = true,
) {
  return useQuery({
    queryKey: operatorQueryKeys.restrictions(params),
    queryFn: () => listOpsRestrictions(params),
    enabled,
  });
}

export function useOpsNoticePreviewQuery(
  reportId: string | null,
  batchId: string | null,
) {
  return useQuery({
    queryKey: operatorQueryKeys.noticePreview(reportId ?? "", batchId ?? ""),
    queryFn: () => previewOpsNotice(reportId!, batchId!),
    enabled: Boolean(reportId && batchId),
  });
}

export function useOpsAuditEventsQuery(params?: PaginationParams, enabled = true) {
  return useQuery({
    queryKey: operatorQueryKeys.auditEvents(params),
    queryFn: () => listOpsAuditEvents(params),
    enabled,
  });
}
