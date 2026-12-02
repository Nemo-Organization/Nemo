"use client";

import { useState } from "react";

import { PanelSkeleton } from "@/components/shared/feedback/panel-skeleton";
import { QueryErrorState } from "@/components/shared/feedback/query-error-state";
import { useApiErrorToast } from "@/hooks/use-api-error-toast";
import { usePageParam } from "@/hooks/use-tab-param";
import { useCreateAnalysisMutation } from "../../hooks/use-transfer-mutations";
import {
  useAnalysesQuery,
  useAnalysisQuery,
  useOrdersQuery,
  useTransfersQuery,
} from "../../hooks/use-transfer-queries";
import type { AnalysisDto } from "../../types/transfer.types";
import { AnalysisResultCard } from "./analysis-result-card";
import { MessageCheckForm } from "./message-check-form";

export function MessageCheckTab({
  onCreateReport,
}: {
  onCreateReport: (analysis: AnalysisDto) => void;
}) {
  const notifyError = useApiErrorToast();
  const analysesQuery = useAnalysesQuery({ limit: 50 });
  const ordersQuery = useOrdersQuery({ limit: 50 });
  const transfersQuery = useTransfersQuery({ limit: 50 });
  const createAnalysisMutation = useCreateAnalysisMutation();

  const [file, setFile] = useState<File | null>(null);
  const [text, setText] = useState("");
  const [transferId, setTransferId] = useState("");
  const [orderId, setOrderId] = useState("");
  const [selectedId, setSelectedId] = usePageParam("analysis");

  const loadedAnalyses = analysesQuery.data?.items ?? [];
  const matchedInList = selectedId
    ? loadedAnalyses.find((a) => a.id === selectedId) ?? null
    : null;
  const missingSelectedId =
    selectedId && analysesQuery.isSuccess && !matchedInList ? selectedId : null;
  const selectedAnalysisQuery = useAnalysisQuery(missingSelectedId);

  if (analysesQuery.isPending || ordersQuery.isPending || transfersQuery.isPending) {
    return <PanelSkeleton />;
  }
  if (analysesQuery.isError) {
    return (
      <QueryErrorState
        error={analysesQuery.error}
        onRetry={() => void analysesQuery.refetch()}
      />
    );
  }

  const analyses = analysesQuery.data.items;
  const selectedAnalysis =
    matchedInList ?? selectedAnalysisQuery.data ?? analyses[0] ?? null;

  const handleAnalyze = async (payload: {
    image?: File;
    text?: string;
    transferId?: string;
    orderId?: string;
  }) => {
    try {
      const result = await createAnalysisMutation.mutateAsync({
        client_request_id: crypto.randomUUID(),
        image: payload.image,
        text: payload.text,
        transfer_id: payload.transferId,
        order_id: payload.orderId,
      });
      setSelectedId(result.id);
    } catch (error) {
      notifyError(error);
    }
  };

  return (
    <div className="grid grid-cols-1 items-start gap-6 lg:grid-cols-2">
      <div className="lg:sticky lg:top-32 xl:top-20">
        <MessageCheckForm
          transfers={transfersQuery.data?.items ?? []}
          orders={ordersQuery.data?.items ?? []}
          file={file}
          text={text}
          transferId={transferId}
          orderId={orderId}
          isPending={createAnalysisMutation.isPending}
          onFileChange={setFile}
          onTextChange={setText}
          onTransferChange={setTransferId}
          onOrderChange={setOrderId}
          onAnalyze={(payload) => void handleAnalyze(payload)}
        />
      </div>
      <AnalysisResultCard
        result={selectedAnalysis}
        history={analyses}
        onSelectHistory={setSelectedId}
        onCreateReport={onCreateReport}
      />
    </div>
  );
}
