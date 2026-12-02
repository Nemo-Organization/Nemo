"use client";

import { useTranslations } from "next-intl";

import { DataTable } from "@/components/data-table/data-table";
import { PageContainer } from "@/components/layout/page-container";
import { PageHeader } from "@/components/layout/page-header";
import { QueryErrorState } from "@/components/shared/feedback/query-error-state";
import { SessionGate } from "@/components/shared/providers/session-gate";
import { Skeleton } from "@/components/ui/skeleton";
import { useTabParam } from "@/hooks/use-tab-param";
import {
  useOpsHoldsQuery,
  useOpsReportsQuery,
} from "../hooks/use-operator-queries";
import { HOLD_QUEUE_STATUSES, REPORT_STATUSES } from "../types";
import { AuditLogTab } from "./queues/audit-log-tab";
import { holdColumns } from "./queues/hold-columns";
import { QueueToolbar } from "./queues/queue-toolbar";
import { reportColumns } from "./queues/report-columns";
import { RestrictionsQueueTab } from "./queues/restrictions-queue-tab";

const QUEUES = ["reports", "holds", "restrictions", "audit"] as const;
const COMPACT_REPORT_COLUMNS = {
  id: "max-lg:w-[1%] max-lg:whitespace-nowrap",
  recipient: "max-lg:min-w-36",
  status: "max-lg:w-[1%]",
};
const COMPACT_HOLD_COLUMNS = {
  id: "max-lg:min-w-32",
  amount_vnd: "max-lg:w-[1%] max-lg:whitespace-nowrap",
  status: "max-lg:min-w-28",
};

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
  const tReports = useTranslations("operator.reports");
  const tHolds = useTranslations("operator.holds");
  const { active: queue } = useTabParam(QUEUES, {
    fallback: "reports",
    param: "queue",
  });

  const reportsQuery = useOpsReportsQuery({ limit: 100 }, queue === "reports");
  const holdsQuery = useOpsHoldsQuery({ limit: 100 }, queue === "holds");

  if (queue === "restrictions") {
    return <RestrictionsQueueTab />;
  }

  if (queue === "audit") {
    return <AuditLogTab />;
  }

  const reports = reportsQuery.data?.items ?? [];
  const holds = holdsQuery.data?.items ?? [];
  const activeQuery = queue === "reports" ? reportsQuery : holdsQuery;

  if (activeQuery.isPending) {
    return (
      <div className="space-y-3" aria-busy="true">
        <Skeleton className="h-9 w-full max-w-md" />
        <Skeleton className="h-64 w-full" />
      </div>
    );
  }

  if (activeQuery.isError) {
    return (
      <QueryErrorState
        error={activeQuery.error}
        onRetry={() => void activeQuery.refetch()}
      />
    );
  }

  return queue === "reports" ? (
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
          columnLabels={{
            id: tReports("columns.id"),
            recipient: tReports("columns.recipient"),
            status: tReports("columns.status"),
            narrative: tReports("columns.narrative"),
            created_at: tReports("columns.createdAt"),
          }}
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
          columnLabels={{
            id: tHolds("columns.id"),
            customer: tHolds("columns.customer"),
            amount_vnd: tHolds("columns.amount"),
            status: tHolds("columns.status"),
            expires_at: tHolds("columns.deadline"),
          }}
        />
      )}
    />
  );
}
