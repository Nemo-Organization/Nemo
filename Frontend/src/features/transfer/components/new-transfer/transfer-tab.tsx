"use client";

import { useState, type Dispatch, type SetStateAction } from "react";
import { useTranslations } from "next-intl";
import { toast } from "sonner";

import { PanelSkeleton } from "@/components/shared/feedback/panel-skeleton";
import { QueryErrorState } from "@/components/shared/feedback/query-error-state";
import { useApiErrorToast } from "@/hooks/use-api-error-toast";
import { extractApiError, getSessionIdentityEpoch } from "@/lib/api/client";
import {
  useAssessTransferMutation,
  useCancelTransferMutation,
  useConfirmTransferMutation,
  useCreateTransferMutation,
} from "../../hooks/use-transfer-mutations";
import { useRecipientsQuery } from "../../hooks/use-transfer-queries";
import type { RiskAssessmentDto, TransferDto } from "../../types/transfer.types";
import { replaceIfCurrent } from "./assessment-state";
import { RiskAssessmentCard } from "./risk-assessment-card";
import { TransferForm } from "./transfer-form";

export function TransferTab({
  senderAccountId,
  availableBalance,
  activeTransfer,
  onActiveTransferChange,
}: {
  senderAccountId?: string;
  availableBalance: number;
  activeTransfer: TransferDto | null;
  onActiveTransferChange: Dispatch<SetStateAction<TransferDto | null>>;
}) {
  const t = useTranslations("transfer.risk");
  const notifyError = useApiErrorToast();
  const recipientsQuery = useRecipientsQuery({ limit: 50 });

  const createMutation = useCreateTransferMutation();
  const assessMutation = useAssessTransferMutation();
  const confirmMutation = useConfirmTransferMutation();
  const cancelMutation = useCancelTransferMutation();

  const [recipientId, setRecipientId] = useState("");
  const [amountInput, setAmountInput] = useState("");

  if (recipientsQuery.isPending) return <PanelSkeleton />;
  if (recipientsQuery.isError) {
    return (
      <QueryErrorState
        error={recipientsQuery.error}
        onRetry={() => void recipientsQuery.refetch()}
      />
    );
  }

  const isAssessing = createMutation.isPending || assessMutation.isPending;
  const isActionBusy = confirmMutation.isPending || cancelMutation.isPending || assessMutation.isPending;

  const handleSubmit = async ({
    recipientId: targetId,
    amount,
  }: {
    recipientId: string;
    amount: number;
  }) => {
    if (!senderAccountId) return;
    try {
      const created = await createMutation.mutateAsync({
        client_request_id: crypto.randomUUID(),
        sender_account_id: senderAccountId,
        recipient_account_id: targetId,
        amount_vnd: amount,
      });
      const assessment = await assessMutation.mutateAsync(created.id);
      onActiveTransferChange({ ...created, assessment });
    } catch (error) {
      notifyError(error);
    }
  };

  const handleReassess = async () => {
    if (!activeTransfer) return;
    const expected = activeTransfer;
    const sessionEpoch = getSessionIdentityEpoch();
    const replaceCurrent = (replacement: TransferDto) => {
      onActiveTransferChange((current) =>
        replaceIfCurrent(current, expected, replacement, getSessionIdentityEpoch() === sessionEpoch),
      );
    };
    try {
      const assessment = await assessMutation.mutateAsync(expected.id);
      replaceCurrent({ ...expected, assessment });
    } catch (error) {
      if (getSessionIdentityEpoch() !== sessionEpoch) return;
      const apiErr = extractApiError(error);
      if (apiErr?.current_transfer) {
        replaceCurrent(apiErr.current_transfer as TransferDto);
      }
      notifyError(error);
    }
  };

  const handleConfirm = async (acknowledgedAssessmentId?: string) => {
    if (!activeTransfer) return;
    try {
      const updated = await confirmMutation.mutateAsync({
        transferId: activeTransfer.id,
        payload: acknowledgedAssessmentId
          ? { acknowledged_assessment_id: acknowledgedAssessmentId }
          : {},
      });
      onActiveTransferChange(updated);
    } catch (error) {
      const apiErr = extractApiError(error);
      if (apiErr?.code === "ACKNOWLEDGEMENT_REQUIRED" && apiErr.assessment) {
        onActiveTransferChange({
          ...activeTransfer,
          assessment: apiErr.assessment as RiskAssessmentDto,
        });
        toast.warning(apiErr.message || t("recheckToast"));
        return;
      }
      if (apiErr?.current_transfer) {
        onActiveTransferChange(apiErr.current_transfer as TransferDto);
      }
      notifyError(error);
    }
  };

  const handleCancel = async () => {
    if (!activeTransfer) return;
    try {
      const updated = await cancelMutation.mutateAsync(activeTransfer.id);
      onActiveTransferChange(updated);
    } catch (error) {
      notifyError(error);
    }
  };

  return (
    <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
      <TransferForm
        recipients={recipientsQuery.data.items}
        recipientId={recipientId}
        amount={amountInput}
        availableBalance={availableBalance}
        disabled={activeTransfer?.status === "DRAFT"}
        isSubmitting={isAssessing}
        onRecipientChange={setRecipientId}
        onAmountChange={setAmountInput}
        onSubmit={(payload) => void handleSubmit(payload)}
      />
      <RiskAssessmentCard
        transfer={activeTransfer}
        isBusy={isActionBusy}
        onReassess={() => void handleReassess()}
        onConfirm={(ackId) => void handleConfirm(ackId)}
        onCancel={() => void handleCancel()}
        onReset={() => onActiveTransferChange(null)}
      />
    </div>
  );
}
