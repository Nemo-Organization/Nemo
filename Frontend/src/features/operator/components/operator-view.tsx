"use client";

import { useTranslations } from "next-intl";

import { DataTable } from "@/components/data-table/data-table";
import { PageContainer } from "@/components/layout/page-container";
import { PageHeader } from "@/components/layout/page-header";
import { QueryErrorState } from "@/components/shared/feedback/query-error-state";
import { SessionGate } from "@/components/shared/providers/session-gate";
import { Skeleton } from "@/components/ui/skeleton";
import { useTabParam } from "@/hooks/use-tab-param";
import { cn } from "@/lib/utils";
import {
  useOpsHoldsQuery,
  useOpsReportsQuery,
} from "../hooks/use-operator-queries";
import { HOLD_QUEUE_STATUSES, REPORT_STATUSES } from "../types";
import { holdColumns } from "./queues/hold-columns";
import { QueueToolbar } from "./queues/queue-toolbar";
import { reportColumns } from "./queues/report-columns";

const QUEUES = ["reports", "holds"] as const;
const COMPACT_REPORT_COLUMNS = { id: "max-lg:w-[28%]", recipient: "", status: "max-lg:w-[29%]" };
const COMPACT_HOLD_COLUMNS = { id: "max-lg:w-[30%]", amount_vnd: "max-lg:w-[26%]", status: "" };
type QueueKey = (typeof QUEUES)[number];

export function OperatorView() {
  const t = useTranslations("operator");

  return (
    <PageContainer className="space-y-6">
      <PageHeader title={t("title")} description={t("description")} />
      <SessionGate role="OPERATOR">
        <OperatorQueues />
      </SessionGate>
    </PageContainer>
  );
}

function OperatorQueues() {
  const t = useTranslations("operator");
  const tReports = useTranslations("operator.reports");
  const tHolds = useTranslations("operator.holds");
  const { active: queue, setActive: setQueue } = useTabParam(QUEUES, {
    fallback: "reports",
    param: "queue",
  });

  const reportsQuery = useOpsReportsQuery({ limit: 100 }, queue === "reports");
  const holdsQuery = useOpsHoldsQuery({ limit: 100 }, queue === "holds");

  const reports = reportsQuery.data?.items ?? [];
  const holds = holdsQuery.data?.items ?? [];

  const openReports = reportsQuery.data
    ? reports.filter((r) => r.status === "RECEIVED" || r.status === "IN_REVIEW").length
    : null;
  const pendingHolds = holdsQuery.data
    ? holds.filter((h) => h.status === "RISK_HELD").length
    : null;

  const tabs: { key: QueueKey; label: string; count: number | null }[] = [
    { key: "reports", label: t("queues.reports"), count: openReports },
    { key: "holds", label: t("queues.holds"), count: pendingHolds },
  ];

  const activeQuery = queue === "reports" ? reportsQuery : holdsQuery;

  return (
    <>
      <div
        role="group"
        aria-label={t("queues.label")}
        className="inline-grid w-full grid-cols-2 border border-border bg-background sm:inline-flex sm:w-auto"
      >
        {tabs.map((tab) => (
          <button
            key={tab.key}
            type="button"
            aria-pressed={queue === tab.key}
            onClick={() => setQueue(tab.key)}
            className={cn(
              "flex min-w-0 items-center justify-center gap-2 px-3 py-2 text-sm font-medium transition-colors sm:px-4",
              queue === tab.key
                ? "bg-primary text-primary-foreground"
                : "text-muted-foreground hover:text-foreground",
            )}
          >
            {tab.label}
            {tab.count !== null && (
              <span className="shrink-0 tabular-nums text-xs opacity-80">{tab.count}</span>
            )}
          </button>
        ))}
      </div>

      {activeQuery.isPending ? (
        <div className="space-y-3" aria-busy="true">
          <Skeleton className="h-9 w-full max-w-md" />
          <Skeleton className="h-64 w-full" />
        </div>
      ) : activeQuery.isError ? (
        <QueryErrorState
          error={activeQuery.error}
          onRetry={() => void activeQuery.refetch()}
        />
      ) : queue === "reports" ? (
        <DataTable
          columns={reportColumns}
          data={reports}
          compactColumns={COMPACT_REPORT_COLUMNS}
          renderToolbar={(table) => (
            <QueueToolbar
              table={table}
              filterPlaceholder={tReports("toolbar.filterPlaceholder")}
              statusTitle={tReports("toolbar.status")}
              statusOptions={REPORT_STATUSES.map((value) => ({
                value,
                label: tReports(`status.${value}`),
              }))}
              resetLabel={tReports("toolbar.reset")}
            />
          )}
        />
      ) : (
        <DataTable
          columns={holdColumns}
          data={holds}
          compactColumns={COMPACT_HOLD_COLUMNS}
          renderToolbar={(table) => (
            <QueueToolbar
              table={table}
              filterPlaceholder={tHolds("toolbar.filterPlaceholder")}
              statusTitle={tHolds("toolbar.status")}
              statusOptions={HOLD_QUEUE_STATUSES.map((value) => ({
                value,
                label: tHolds(`status.${value}`),
              }))}
              resetLabel={tHolds("toolbar.reset")}
            />
          )}
        />
      )}
    </>
  );
}
