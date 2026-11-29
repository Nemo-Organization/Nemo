"use client";

import { useTranslations } from "next-intl";
import { toast } from "sonner";

import { PanelSkeleton } from "@/components/shared/feedback/panel-skeleton";
import { QueryErrorState } from "@/components/shared/feedback/query-error-state";
import { useApiErrorToast } from "@/hooks/use-api-error-toast";
import { useCreateReportMutation } from "../../hooks/use-transfer-mutations";
import {
  useAnalysesQuery,
  useOwnReportsQuery,
  useRecipientsQuery,
  useTransfersQuery,
} from "../../hooks/use-transfer-queries";
import { MyReportsCard } from "./my-reports-card";
import { ReportCreateCard } from "./report-create-card";

export function ReportsTab({
  evidenceId,
  onEvidenceChange,
}: {
  evidenceId: string;
  onEvidenceChange: (id: string) => void;
}) {
  const t = useTranslations("transfer.reports");
  const notifyError = useApiErrorToast();
  const reportsQuery = useOwnReportsQuery({ limit: 50 });
  const recipientsQuery = useRecipientsQuery({ limit: 50 });
  const transfersQuery = useTransfersQuery({ limit: 50 });
  const analysesQuery = useAnalysesQuery({ limit: 50 });
  const createReportMutation = useCreateReportMutation();

  if (reportsQuery.isPending || recipientsQuery.isPending) {
    return <PanelSkeleton />;
  }
  if (reportsQuery.isError) {
    return (
      <QueryErrorState
        error={reportsQuery.error}
        onRetry={() => void reportsQuery.refetch()}
      />
    );
  }

  const handleSubmit = async (payload: {
    recipientId: string;
    transferId?: string;
    analysisId?: string;
    narrative: string;
  }) => {
    try {
      await createReportMutation.mutateAsync({
        client_request_id: crypto.randomUUID(),
        recipient_account_id: payload.recipientId,
        transfer_id: payload.transferId,
        analysis_id: payload.analysisId,
        narrative: payload.narrative,
      });
      onEvidenceChange("");
      toast.success(t("submittedToast"));
      return true;
    } catch (error) {
      notifyError(error);
      return false;
    }
  };

  return (
    <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
      <ReportCreateCard
        recipients={recipientsQuery.data?.items ?? []}
        transfers={transfersQuery.data?.items ?? []}
        evidences={analysesQuery.data?.items ?? []}
        evidenceId={evidenceId}
        isSubmitting={createReportMutation.isPending}
        onEvidenceChange={onEvidenceChange}
        onSubmitReport={handleSubmit}
      />
      <MyReportsCard
        reports={reportsQuery.data.items}
        recipients={recipientsQuery.data?.items ?? []}
      />
    </div>
  );
}
