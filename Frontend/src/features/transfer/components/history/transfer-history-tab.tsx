"use client";

import { useState } from "react";
import { useTranslations } from "next-intl";
import { toast } from "sonner";

import { PanelSkeleton } from "@/components/shared/feedback/panel-skeleton";
import { QueryErrorState } from "@/components/shared/feedback/query-error-state";
import { useApiErrorToast } from "@/hooks/use-api-error-toast";
import { extractApiError } from "@/lib/api/client";
import {
  useCancelTransferMutation,
  useConfirmTransferMutation,
} from "../../hooks/use-transfer-mutations";
import { useTransfersQuery } from "../../hooks/use-transfer-queries";
import type { RiskAssessmentDto, TransferDto } from "../../types/transfer.types";
import { TransferHistoryCard } from "./transfer-history-card";

export function TransferHistoryTab({
  onSyncTransfer,
  onNeedsReack,
}: {
  onSyncTransfer: (transfer: TransferDto) => void;
  onNeedsReack: (transfer: TransferDto) => void;
}) {
  const t = useTranslations("transfer.risk");
  const notifyError = useApiErrorToast();
  const transfersQuery = useTransfersQuery({ limit: 50 });
  const confirmMutation = useConfirmTransferMutation();
  const cancelMutation = useCancelTransferMutation();
  const [busyId, setBusyId] = useState<string | null>(null);

  if (transfersQuery.isPending) return <PanelSkeleton columns={1} />;
  if (transfersQuery.isError) {
    return (
      <QueryErrorState
        error={transfersQuery.error}
        onRetry={() => void transfersQuery.refetch()}
      />
    );
  }

  const transfers = transfersQuery.data.items;

  const handleCancel = async (transferId: string) => {
    setBusyId(transferId);
    try {
      const updated = await cancelMutation.mutateAsync(transferId);
      onSyncTransfer(updated);
    } catch (error) {
      notifyError(error);
    } finally {
      setBusyId(null);
    }
  };

  const handleConfirmReady = async (transferId: string) => {
    setBusyId(transferId);
    try {
      const updated = await confirmMutation.mutateAsync({ transferId });
      onSyncTransfer(updated);
    } catch (error) {
      const apiErr = extractApiError(error);
      if (apiErr?.code === "ACKNOWLEDGEMENT_REQUIRED" && apiErr.assessment) {
        const current = transfers.find((item) => item.id === transferId);
        if (current) {
          onNeedsReack({
            ...current,
            assessment: apiErr.assessment as RiskAssessmentDto,
          });
        }
        toast.warning(apiErr.message || t("recheckToast"));
        return;
      }
      notifyError(error);
    } finally {
      setBusyId(null);
    }
  };

  return (
    <TransferHistoryCard
      transfers={transfers}
      busyTransferId={busyId}
      onCancel={(id) => void handleCancel(id)}
      onConfirmReady={(id) => void handleConfirmReady(id)}
    />
  );
}
