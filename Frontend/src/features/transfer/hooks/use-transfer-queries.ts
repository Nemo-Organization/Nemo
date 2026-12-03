"use client";

import {
  keepPreviousData,
  useQuery,
  type UseQueryOptions,
} from "@tanstack/react-query";

import { paginatedKey, type PaginationParams } from "@/lib/api/client";
import {
  getAnalysis,
  getMe,
  listAnalyses,
  listNotifications,
  listOrders,
  listOwnReports,
  listRecipients,
  listTransfers,
} from "../services";
import type {
  NoticeListDto,
  TransferListDto,
  TransferListParams,
} from "../types/transfer.types";

export const transferQueryKeys = {
  all: ["transfer"] as const,
  me: () => ["transfer", "me"] as const,
  recipients: (params?: PaginationParams) =>
    paginatedKey(["transfer", "recipients"] as const, params),
  orders: (params?: PaginationParams) =>
    paginatedKey(["transfer", "orders"] as const, params),
  transfers: (params?: TransferListParams) =>
    paginatedKey(["transfer", "transfers"] as const, params),
  analyses: (params?: PaginationParams) =>
    paginatedKey(["transfer", "analyses"] as const, params),
  analysis: (id: string) => ["transfer", "analysis", id] as const,
  reports: (params?: PaginationParams) =>
    paginatedKey(["transfer", "reports"] as const, params),
  notifications: (params?: PaginationParams) =>
    paginatedKey(["transfer", "notifications"] as const, params),
};

export function useMeQuery(enabled = true) {
  return useQuery({
    queryKey: transferQueryKeys.me(),
    queryFn: getMe,
    refetchOnWindowFocus: "always",
    enabled,
  });
}

export function useRecipientsQuery(params?: PaginationParams, enabled = true) {
  return useQuery({
    queryKey: transferQueryKeys.recipients(params),
    queryFn: () => listRecipients(params),
    enabled,
  });
}

export function useOrdersQuery(params?: PaginationParams, enabled = true) {
  return useQuery({
    queryKey: transferQueryKeys.orders(params),
    queryFn: () => listOrders(params),
    enabled,
  });
}

export function useTransfersQuery(
  params?: TransferListParams,
  enabled = true,
  options?: Pick<
    UseQueryOptions<TransferListDto>,
    "refetchInterval" | "placeholderData"
  >,
) {
  const listParams = { ...params, direction: params?.direction ?? "OUTGOING" } as const;
  return useQuery({
    queryKey: transferQueryKeys.transfers(listParams),
    queryFn: () => listTransfers(listParams),
    refetchOnMount: "always",
    refetchOnWindowFocus: "always",
    refetchInterval: options?.refetchInterval,
    placeholderData: options?.placeholderData,
    enabled,
  });
}

export function useAnalysesQuery(params?: PaginationParams, enabled = true) {
  return useQuery({
    queryKey: transferQueryKeys.analyses(params),
    queryFn: () => listAnalyses(params),
    enabled,
  });
}

export function useAnalysisQuery(analysisId: string | null) {
  return useQuery({
    queryKey: transferQueryKeys.analysis(analysisId ?? ""),
    queryFn: () => getAnalysis(analysisId!),
    enabled: Boolean(analysisId),
  });
}

export function useOwnReportsQuery(params?: PaginationParams, enabled = true) {
  return useQuery({
    queryKey: transferQueryKeys.reports(params),
    queryFn: () => listOwnReports(params),
    placeholderData: keepPreviousData,
    enabled,
  });
}

export function useNotificationsQuery(
  params?: PaginationParams,
  enabled = true,
  options?: Pick<
    UseQueryOptions<NoticeListDto>,
    "refetchInterval" | "placeholderData"
  >,
) {
  return useQuery({
    queryKey: transferQueryKeys.notifications(params),
    queryFn: () => listNotifications(params),
    refetchOnMount: "always",
    refetchOnWindowFocus: "always",
    refetchInterval: options?.refetchInterval,
    placeholderData: options?.placeholderData ?? keepPreviousData,
    enabled,
  });
}
