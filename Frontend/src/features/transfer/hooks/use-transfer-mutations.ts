"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useLocale } from "next-intl";

import { SESSION_QUERY_KEY } from "@/lib/api/session";
import {
  assessTransfer,
  cancelTransfer,
  confirmTransfer,
  createAnalysis,
  createReport,
  createTransfer,
  markNotificationRead,
} from "../services";
import type {
  ConfirmTransferRequest,
  CreateAnalysisRequest,
  CreateReportRequest,
  CreateTransferRequest,
} from "../types/transfer.types";
import { transferQueryKeys } from "./use-transfer-queries";

export function useCreateTransferMutation() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (payload: CreateTransferRequest) => createTransfer(payload),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: transferQueryKeys.transfers() });
    },
  });
}

export function useAssessTransferMutation() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (transferId: string) => assessTransfer(transferId),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: transferQueryKeys.transfers() });
    },
  });
}

export function useConfirmTransferMutation() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({
      transferId,
      payload,
    }: {
      transferId: string;
      payload?: ConfirmTransferRequest;
    }) => confirmTransfer(transferId, payload),
    onSuccess: (transfer) => {
      void queryClient.invalidateQueries({ queryKey: SESSION_QUERY_KEY });
      void queryClient.invalidateQueries({ queryKey: transferQueryKeys.me() });
      void queryClient.invalidateQueries({ queryKey: transferQueryKeys.transfers() });
      queryClient.setQueryData(transferQueryKeys.transfer(transfer.id), transfer);
    },
  });
}

export function useCancelTransferMutation() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (transferId: string) => cancelTransfer(transferId),
    onSuccess: (transfer) => {
      void queryClient.invalidateQueries({ queryKey: SESSION_QUERY_KEY });
      void queryClient.invalidateQueries({ queryKey: transferQueryKeys.me() });
      void queryClient.invalidateQueries({ queryKey: transferQueryKeys.transfers() });
      queryClient.setQueryData(transferQueryKeys.transfer(transfer.id), transfer);
    },
  });
}

export function useCreateAnalysisMutation() {
  const locale = useLocale();
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (payload: CreateAnalysisRequest) => createAnalysis(payload, locale),
    onSuccess: (analysis) => {
      queryClient.setQueryData(transferQueryKeys.analysis(analysis.id), analysis);
      void queryClient.invalidateQueries({ queryKey: transferQueryKeys.analyses() });
    },
  });
}

export function useCreateReportMutation() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (payload: CreateReportRequest) => createReport(payload),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: transferQueryKeys.reports() });
    },
  });
}

export function useMarkNotificationReadMutation() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (noticeId: string) => markNotificationRead(noticeId),
    onSuccess: () => {
      void queryClient.invalidateQueries({
        queryKey: transferQueryKeys.notifications(),
      });
    },
  });
}
