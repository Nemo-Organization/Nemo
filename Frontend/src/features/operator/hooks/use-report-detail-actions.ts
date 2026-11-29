"use client";

import { useState } from "react";
import { useTranslations } from "next-intl";
import { toast } from "sonner";

import { useApiErrorToast } from "@/hooks/use-api-error-toast";
import { computeRestrictionExpiry } from "../lib/restriction-expiry";
import type {
  InvestigationDto,
  RestrictionActionDto,
} from "../types";
import type { ReviewAction } from "../components/report/report-review-actions";
import {
  useCreateOpsRestrictionMutation,
  useInvestigateOpsReportMutation,
  usePublishOpsNoticesMutation,
  useReviewOpsReportMutation,
  useRevokeOpsRestrictionMutation,
} from "./use-operator-mutations";

// Encapsulates report review, investigation, restriction, and notice mutations.
export function useReportDetailActions(reportId: string, recipientId: string) {
  const t = useTranslations("operator");
  const notifyError = useApiErrorToast();

  const reviewMutation = useReviewOpsReportMutation();
  const investigateMutation = useInvestigateOpsReportMutation();
  const createRestrictionMutation = useCreateOpsRestrictionMutation();
  const revokeRestrictionMutation = useRevokeOpsRestrictionMutation();
  const publishNoticeMutation = usePublishOpsNoticesMutation();

  const [latestRun, setLatestRun] = useState<InvestigationDto | null>(null);

  const reviewReport = async (next: ReviewAction, reason: string) => {
    try {
      await reviewMutation.mutateAsync({
        reportId,
        payload: { status: next, reason },
      });
      toast.success(t(`reports.actions.${next}Done`));
      return true;
    } catch (error) {
      notifyError(error);
      return false;
    }
  };

  const runInvestigation = async () => {
    try {
      const result = await investigateMutation.mutateAsync({
        reportId,
        payload: { client_request_id: crypto.randomUUID() },
      });
      setLatestRun(result);
    } catch (error) {
      notifyError(error);
    }
  };

  const createRestriction = async (action: RestrictionActionDto, reason: string) => {
    try {
      await createRestrictionMutation.mutateAsync({
        recipient_account_id: recipientId,
        action,
        reason,
        evidence_report_ids: [reportId],
        expires_at: computeRestrictionExpiry(),
      });
      toast.success(t("decision.created"));
      return true;
    } catch (error) {
      notifyError(error);
      return false;
    }
  };

  const revokeRestriction = async (restrictionId: string, reason: string) => {
    try {
      await revokeRestrictionMutation.mutateAsync({
        restrictionId,
        payload: { reason },
      });
      toast.success(t("decision.revoked"));
      return true;
    } catch (error) {
      notifyError(error);
      return false;
    }
  };

  const publishNotice = async (payload: {
    batch_id: string;
    title: string;
    body: string;
  }) => {
    try {
      const result = await publishNoticeMutation.mutateAsync({ reportId, payload });
      toast.success(t("notice.published", { count: result.recipient_count }));
      return true;
    } catch (error) {
      notifyError(error);
      return false;
    }
  };

  return {
    latestRun,
    isReviewing: reviewMutation.isPending,
    isInvestigating: investigateMutation.isPending,
    isRestrictionBusy:
      createRestrictionMutation.isPending || revokeRestrictionMutation.isPending,
    isPublishingNotice: publishNoticeMutation.isPending,
    reviewReport,
    runInvestigation,
    createRestriction,
    revokeRestriction,
    publishNotice,
  };
}
