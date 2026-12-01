"use client";

import { useState } from "react";
import { useTranslations } from "next-intl";
import { ArrowClockwiseIcon } from "@phosphor-icons/react/ssr";
import { toast } from "sonner";

import { PanelSkeleton } from "@/components/shared/feedback/panel-skeleton";
import { QueryErrorState } from "@/components/shared/feedback/query-error-state";
import { Button } from "@/components/ui/button";
import { useApiErrorToast } from "@/hooks/use-api-error-toast";
import { useTabParam } from "@/hooks/use-tab-param";
import { extractApiError } from "@/lib/api/client";
import {
  useCancelTransferMutation,
  useConfirmTransferMutation,
} from "../../hooks/use-transfer-mutations";
import { useTransfersQuery } from "../../hooks/use-transfer-queries";
import type { RiskAssessmentDto, TransferDto } from "../../types/transfer.types";
import { TransferHistoryCard } from "./transfer-history-card";

const DIRECTIONS = ["OUTGOING", "INCOMING"] as const;

export function TransferHistoryTab({
  refreshBalance,
  isRefreshingBalance,
  onSyncTransfer,
  onNeedsReack,
}: {
  refreshBalance: () => Promise<unknown>;
  isRefreshingBalance: boolean;
  onSyncTransfer: (transfer: TransferDto) => void;
  onNeedsReack: (transfer: TransferDto) => void;
}) {
  const t = useTranslations("transfer.history");
  const tRisk = useTranslations("transfer.risk");
  const notifyError = useApiErrorToast();
  const { active: direction, setActive: setDirection } = useTabParam(DIRECTIONS, {
    param: "direction",
    fallback: "OUTGOING",
  });
  const transfersQuery = useTransfersQuery({ limit: 50, direction });
  const confirmMutation = useConfirmTransferMutation();
  const cancelMutation = useCancelTransferMutation();
  const [busyId, setBusyId] = useState<string | null>(null);

  const transfers = (transfersQuery.data?.items ?? []).filter((item) =>
    direction === "INCOMING"
      ? item.direction === "INCOMING" && item.status === "SUCCEEDED"
      : item.direction !== "INCOMING",
  );
  const isRefreshing = transfersQuery.isFetching || isRefreshingBalance;

  function refreshHistoryAndBalance() {
    void Promise.all([refreshBalance(), transfersQuery.refetch()]);
  }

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
        toast.warning(apiErr.message || tRisk("recheckToast"));
        return;
      }
      notifyError(error);
    } finally {
      setBusyId(null);
    }
  };

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div role="group" aria-label={t("directionLabel")} className="flex gap-1">
          {DIRECTIONS.map((value) => (
            <Button
              key={value}
              type="button"
              variant={value === direction ? "default" : "outline"}
              aria-pressed={value === direction}
              onClick={() => setDirection(value)}
            >
              {t(`directions.${value}`)}
            </Button>
          ))}
        </div>
        <Button
          type="button"
          variant="outline"
          disabled={isRefreshing}
          onClick={refreshHistoryAndBalance}
        >
          <ArrowClockwiseIcon data-icon="inline-start" />
          {isRefreshing ? t("refreshing") : t("refresh")}
        </Button>
      </div>
      {transfersQuery.isPending ? (
        <PanelSkeleton columns={1} />
      ) : transfersQuery.isError ? (
        <QueryErrorState error={transfersQuery.error} onRetry={refreshHistoryAndBalance} />
      ) : (
        <TransferHistoryCard
          key={direction}
          direction={direction}
          transfers={transfers}
          busyTransferId={busyId}
          onCancel={(id) => void handleCancel(id)}
          onConfirmReady={(id) => void handleConfirmReady(id)}
        />
      )}
    </div>
  );
}
