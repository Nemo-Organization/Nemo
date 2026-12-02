"use client";

import { useState } from "react";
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

const REPORTS_PAGE_SIZE = 5;

export function ReportsTab({
  evidenceId,
  onEvidenceChange,
}: {
  evidenceId: string;
  onEvidenceChange: (id: string) => void;
}) {
  const t = useTranslations("transfer.reports");
  const notifyError = useApiErrorToast();
  const [page, setPage] = useState(1);
  const reportsQuery = useOwnReportsQuery({
    limit: REPORTS_PAGE_SIZE,
    offset: (page - 1) * REPORTS_PAGE_SIZE,
  });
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

  const totalReports = reportsQuery.data.total;
  const totalPages = Math.max(1, Math.ceil(totalReports / REPORTS_PAGE_SIZE));
  const currentPage = Math.min(page, totalPages);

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
      setPage(1);
      onEvidenceChange("");
      toast.success(t("submittedToast"));
      return true;
    } catch (error) {
      notifyError(error);
      return false;
    }
  };

  return (
    <div className="grid grid-cols-1 items-start gap-6 lg:grid-cols-2">
      <div className="lg:sticky lg:top-32 xl:top-20">
        <ReportCreateCard
          recipients={recipientsQuery.data?.items ?? []}
          transfers={transfersQuery.data?.items ?? []}
          evidences={analysesQuery.data?.items ?? []}
          evidenceId={evidenceId}
          isSubmitting={createReportMutation.isPending}
          onEvidenceChange={onEvidenceChange}
          onSubmitReport={handleSubmit}
        />
      </div>
      <MyReportsCard
        reports={reportsQuery.data.items}
        recipients={recipientsQuery.data?.items ?? []}
        page={currentPage}
        totalPages={totalPages}
        isFetching={reportsQuery.isFetching}
        onPageChange={(nextPage) => setPage(Math.min(Math.max(1, nextPage), totalPages))}
      />
    </div>
  );
}
