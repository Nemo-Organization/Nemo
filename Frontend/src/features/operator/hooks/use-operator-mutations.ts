"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useLocale } from "next-intl";

import {
  createOpsRestriction,
  investigateOpsReport,
  publishOpsNotices,
  reviewOpsHold,
  reviewOpsReport,
  revokeOpsRestriction,
} from "../services";
import type {
  CreateRestrictionRequest,
  InvestigateReportRequest,
  PublishNoticeRequest,
  ReviewHoldRequest,
  ReviewReportRequest,
  RevokeRestrictionRequest,
} from "../types";
import { operatorQueryKeys } from "./use-operator-queries";

export function useReviewOpsReportMutation() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({
      reportId,
      payload,
    }: {
      reportId: string;
      payload: ReviewReportRequest;
    }) => reviewOpsReport(reportId, payload),
    onSuccess: (_data, { reportId }) => {
      void queryClient.invalidateQueries({ queryKey: operatorQueryKeys.reports() });
      void queryClient.invalidateQueries({ queryKey: operatorQueryKeys.report(reportId) });
      void queryClient.invalidateQueries({ queryKey: operatorQueryKeys.auditEvents() });
    },
  });
}

export function useInvestigateOpsReportMutation() {
  const locale = useLocale();
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({
      reportId,
      payload,
    }: {
      reportId: string;
      payload: InvestigateReportRequest;
    }) => investigateOpsReport(reportId, payload, locale),
    onSuccess: (_data, { reportId }) => {
      void queryClient.invalidateQueries({ queryKey: operatorQueryKeys.report(reportId) });
      void queryClient.invalidateQueries({ queryKey: operatorQueryKeys.auditEvents() });
    },
  });
}

export function useReviewOpsHoldMutation() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({
      transferId,
      payload,
    }: {
      transferId: string;
      payload: ReviewHoldRequest;
    }) => reviewOpsHold(transferId, payload),
    onSuccess: (_data, { transferId }) => {
      void queryClient.invalidateQueries({ queryKey: operatorQueryKeys.holds() });
      void queryClient.invalidateQueries({ queryKey: operatorQueryKeys.hold(transferId) });
      void queryClient.invalidateQueries({ queryKey: operatorQueryKeys.auditEvents() });
    },
  });
}

export function useCreateOpsRestrictionMutation() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (payload: CreateRestrictionRequest) => createOpsRestriction(payload),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: operatorQueryKeys.all });
    },
  });
}

export function useRevokeOpsRestrictionMutation() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({
      restrictionId,
      payload,
    }: {
      restrictionId: string;
      payload: RevokeRestrictionRequest;
    }) => revokeOpsRestriction(restrictionId, payload),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: operatorQueryKeys.all });
    },
  });
}

export function usePublishOpsNoticesMutation() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({
      reportId,
      payload,
    }: {
      reportId: string;
      payload: PublishNoticeRequest;
    }) => publishOpsNotices(reportId, payload),
    onSuccess: (_data, { reportId, payload }) => {
      void queryClient.invalidateQueries({ queryKey: operatorQueryKeys.report(reportId) });
      void queryClient.invalidateQueries({
        queryKey: operatorQueryKeys.noticePreview(reportId, payload.batch_id),
      });
      void queryClient.invalidateQueries({ queryKey: operatorQueryKeys.auditEvents() });
    },
  });
}
