"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { useTranslations } from "next-intl";

import { PageContainer } from "@/components/layout/page-container";
import { TabPanelMotion } from "@/components/motion/tab-panel-motion";
import { QueryErrorState } from "@/components/shared/feedback/query-error-state";
import { SessionGate } from "@/components/shared/providers/session-gate";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { setPageParam, setPageParams, useTabParam } from "@/hooks/use-tab-param";
import { useHeldTransferWatcher } from "../hooks/use-held-transfer-watcher";
import { useNotificationWatcher } from "../hooks/use-notification-watcher";
import { useMeQuery } from "../hooks/use-transfer-queries";
import type { AccountBalance, TransferDto } from "../types/transfer.types";
import { AlertsTab } from "./alerts/alerts-tab";
import { BalanceSummary } from "./balance-summary";
import { TransferHistoryTab } from "./history/transfer-history-tab";
import { MessageCheckTab } from "./message-check/message-check-tab";
import { TransferTab } from "./new-transfer/transfer-tab";
import { RefundsTab } from "./refunds/refunds-tab";
import { ReportsTab } from "./reports/reports-tab";

const TABS = ["transfer", "check", "refund", "alerts", "history", "reports"] as const;

export function TransferView() {
  return (
    <PageContainer className="space-y-6">
      <SessionGate role="CUSTOMER">
        <TransferContent />
      </SessionGate>
    </PageContainer>
  );
}

function TransferContent() {
  const t = useTranslations("transfer");
  const {
    active: activeTab,
    setActive: changeTab,
    direction: panelDirection,
  } = useTabParam(TABS, { fallback: "transfer" });

  const meQuery = useMeQuery();
  const refetchMe = meQuery.refetch;
  const [activeTransfer, setActiveTransfer] = useState<TransferDto | null>(null);
  const [selectedEvidenceId, setSelectedEvidenceId] = useState("");
  const prevTabRef = useRef(activeTab);

  useEffect(() => {
    if (prevTabRef.current !== activeTab) {
      prevTabRef.current = activeTab;
      if (activeTab === "transfer") {
        void refetchMe();
      }
    }
  }, [activeTab, refetchMe]);

  const syncTransfer = useCallback((updated: TransferDto) => {
    setActiveTransfer((prev) =>
      prev?.id === updated.id
        ? { ...updated, assessment: updated.assessment ?? prev.assessment }
        : prev,
    );
  }, []);

  const openApprovedTransfer = useCallback(
    (transfer: TransferDto) => {
      syncTransfer(transfer);
      setPageParams({ direction: "OUTGOING", tab: "history" });
    },
    [syncTransfer],
  );

  const openAlerts = useCallback(() => {
    setPageParam("tab", "alerts");
  }, []);

  useHeldTransferWatcher({
    onSyncTransfer: syncTransfer,
    onOpenApproved: openApprovedTransfer,
  });

  useNotificationWatcher({
    onOpenAlerts: openAlerts,
  });

  if (meQuery.isPending) {
    return (
      <div className="space-y-4" aria-busy="true">
        <Skeleton className="h-32 w-full" />
        <Skeleton className="h-64 w-full" />
      </div>
    );
  }

  if (meQuery.isLoadingError) {
    return <QueryErrorState error={meQuery.error} onRetry={() => void meQuery.refetch()} />;
  }

  const primaryAccount = meQuery.data.accounts[0];
  const account: AccountBalance = {
    balance: primaryAccount?.balance_vnd ?? 0,
    held: primaryAccount?.reserved_vnd ?? 0,
    available: primaryAccount?.available_vnd ?? 0,
  };

  return (
    <TabPanelMotion key={activeTab} direction={panelDirection}>
      {activeTab === "transfer" && (
        <div className="space-y-6">
          <BalanceSummary account={account} />
          {meQuery.isRefetchError && (
            <Alert
              variant="destructive"
              className="flex flex-wrap items-center justify-between gap-2"
            >
              <AlertDescription>{t("balance.refreshError")}</AlertDescription>
              <Button
                type="button"
                size="sm"
                variant="outline"
                disabled={meQuery.isFetching}
                onClick={() => void meQuery.refetch()}
              >
                {t("balance.retryRefresh")}
              </Button>
            </Alert>
          )}
          <TransferTab
            senderAccountId={primaryAccount?.id}
            availableBalance={account.available}
            activeTransfer={activeTransfer}
            onActiveTransferChange={setActiveTransfer}
          />
        </div>
      )}

      {activeTab === "check" && (
        <MessageCheckTab
          onCreateReport={(analysis) => {
            setSelectedEvidenceId(analysis.id);
            changeTab("reports");
          }}
        />
      )}

      {activeTab === "refund" && <RefundsTab />}

      {activeTab === "alerts" && <AlertsTab />}

      {activeTab === "history" && (
        <TransferHistoryTab
          refreshBalance={meQuery.refetch}
          isRefreshingBalance={meQuery.isFetching}
          onSyncTransfer={syncTransfer}
          onNeedsReack={(updated) => {
            setActiveTransfer(updated);
            changeTab("transfer");
          }}
        />
      )}

      {activeTab === "reports" && (
        <ReportsTab
          evidenceId={selectedEvidenceId}
          onEvidenceChange={setSelectedEvidenceId}
        />
      )}
    </TabPanelMotion>
  );
}
