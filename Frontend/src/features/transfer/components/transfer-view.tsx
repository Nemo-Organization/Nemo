"use client";

import { useState } from "react";
import { useTranslations } from "next-intl";
import {
  ArrowsLeftRightIcon,
  ClockCounterClockwiseIcon,
  FlagIcon,
  ReceiptIcon,
  SparkleIcon,
} from "@phosphor-icons/react/ssr";

import { PageContainer } from "@/components/layout/page-container";
import { PageHeader } from "@/components/layout/page-header";
import { PageTabsList } from "@/components/layout/page-tabs";
import { TabPanelMotion } from "@/components/motion/tab-panel-motion";
import { QueryErrorState } from "@/components/shared/feedback/query-error-state";
import { SessionGate } from "@/components/shared/providers/session-gate";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { Tabs, TabsContent } from "@/components/ui/tabs";
import { useTabParam } from "@/hooks/use-tab-param";
import { useMeQuery } from "../hooks/use-transfer-queries";
import type { AccountBalance, TransferDto } from "../types/transfer.types";
import { BalanceSummary } from "./balance-summary";
import { TransferHistoryTab } from "./history/transfer-history-tab";
import { MessageCheckTab } from "./message-check/message-check-tab";
import { TransferTab } from "./new-transfer/transfer-tab";
import { RefundsTab } from "./refunds/refunds-tab";
import { ReportsTab } from "./reports/reports-tab";

const TABS = ["transfer", "check", "refund", "history", "reports"] as const;
type TransferTabKey = (typeof TABS)[number];

const TAB_ICONS = {
  transfer: ArrowsLeftRightIcon,
  check: SparkleIcon,
  refund: ReceiptIcon,
  history: ClockCounterClockwiseIcon,
  reports: FlagIcon,
} satisfies Record<TransferTabKey, unknown>;

export function TransferView() {
  const t = useTranslations("transfer");

  return (
    <PageContainer className="space-y-6">
      <PageHeader title={t("title")} description={t("description")} />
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
  const [activeTransfer, setActiveTransfer] = useState<TransferDto | null>(null);
  const [selectedEvidenceId, setSelectedEvidenceId] = useState("");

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
    <>
      <BalanceSummary account={account} />
      {meQuery.isRefetchError && (
        <Alert variant="destructive" className="flex flex-wrap items-center justify-between gap-2">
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

      <Tabs
        value={activeTab}
        onValueChange={(value) => {
          if (value !== activeTab) {
            changeTab(value as TransferTabKey);
            void meQuery.refetch();
          }
        }}
        className="space-y-5"
      >
        <PageTabsList
          label={t("tabs.label")}
          active={activeTab}
          items={TABS.map((value) => ({
            value,
            label: t(`tabs.${value}`),
            icon: TAB_ICONS[value],
          }))}
        />

        <TabsContent value="transfer" className="mt-0">
          <TabPanelMotion direction={panelDirection}>
            {activeTab === "transfer" && (
              <TransferTab
                senderAccountId={primaryAccount?.id}
                availableBalance={account.available}
                activeTransfer={activeTransfer}
                onActiveTransferChange={setActiveTransfer}
              />
            )}
          </TabPanelMotion>
        </TabsContent>

        <TabsContent value="check" className="mt-0">
          <TabPanelMotion direction={panelDirection}>
            {activeTab === "check" && (
              <MessageCheckTab
                onCreateReport={(analysis) => {
                  setSelectedEvidenceId(analysis.id);
                  changeTab("reports");
                }}
              />
            )}
          </TabPanelMotion>
        </TabsContent>

        <TabsContent value="refund" className="mt-0">
          <TabPanelMotion direction={panelDirection}>
            {activeTab === "refund" && <RefundsTab />}
          </TabPanelMotion>
        </TabsContent>

        <TabsContent value="history" className="mt-0">
          <TabPanelMotion direction={panelDirection}>
            {activeTab === "history" && (
              <TransferHistoryTab
                refreshBalance={meQuery.refetch}
                isRefreshingBalance={meQuery.isFetching}
                onSyncTransfer={(updated) => {
                  if (activeTransfer?.id === updated.id) setActiveTransfer(updated);
                }}
                onNeedsReack={(updated) => {
                  setActiveTransfer(updated);
                  changeTab("transfer");
                }}
              />
            )}
          </TabPanelMotion>
        </TabsContent>

        <TabsContent value="reports" className="mt-0">
          <TabPanelMotion direction={panelDirection}>
            {activeTab === "reports" && (
              <ReportsTab
                evidenceId={selectedEvidenceId}
                onEvidenceChange={setSelectedEvidenceId}
              />
            )}
          </TabPanelMotion>
        </TabsContent>
      </Tabs>
    </>
  );
}
