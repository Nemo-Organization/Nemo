"use client";

import { useTranslations } from "next-intl";
import type { ColumnDef } from "@tanstack/react-table";

import { DataTableColumnHeader } from "@/components/data-table/data-table-column-header";
import type { DataTableFeatures } from "@/components/data-table/data-table-features";
import { DateTime } from "@/components/shared/display/date-time";
import { StatusBadge } from "@/components/shared/display/status-badge";
import { buttonVariants } from "@/components/ui/button";
import { operatorReportRoute } from "@/config/routes";
import { Link } from "@/i18n/navigation";
import { shortId } from "@/lib/format";
import { REPORT_STATUS_TONE } from "@/lib/ui/status-tones";
import { filterByAnyOf } from "../../lib/queue-filters";
import type { OpsReportDto, OpsReportStatusDto } from "../../types";

type ColumnLabelKey =
  | "id"
  | "recipient"
  | "status"
  | "narrative"
  | "createdAt"
  | "actions";

function ColumnLabel({ labelKey }: { labelKey: ColumnLabelKey }) {
  const t = useTranslations("operator.reports.columns");
  return t(labelKey);
}

function StatusCell({ status }: { status: OpsReportStatusDto }) {
  const t = useTranslations("operator.reports.status");
  return (
    <StatusBadge
      tone={REPORT_STATUS_TONE[status]}
      className="h-auto min-h-5 max-w-full max-lg:whitespace-normal"
    >
      {t(status)}
    </StatusBadge>
  );
}

function OpenLink({ reportId }: { reportId: string }) {
  const t = useTranslations("operator.reports");
  return (
    <Link
      href={operatorReportRoute(reportId)}
      className={buttonVariants({ variant: "outline", size: "sm" })}
    >
      {t("open")}
    </Link>
  );
}

export const reportColumns: ColumnDef<DataTableFeatures, OpsReportDto>[] = [
  {
    accessorKey: "id",
    header: ({ column }) => (
      <DataTableColumnHeader column={column} title={<ColumnLabel labelKey="id" />} />
    ),
    cell: ({ row }) => (
      <>
        <Link
          href={operatorReportRoute(row.original.id)}
          className="inline-flex min-h-11 items-center whitespace-nowrap font-mono text-xs text-primary underline lg:hidden"
        >
          {shortId(row.original.id)}
        </Link>
        <span className="hidden font-mono text-xs lg:inline">{shortId(row.original.id)}</span>
      </>
    ),
  },
  {
    id: "recipient",
    accessorFn: (row) =>
      row.recipient?.display_name ?? shortId(row.recipient_account_id),
    header: ({ column }) => (
      <DataTableColumnHeader
        column={column}
        title={<ColumnLabel labelKey="recipient" />}
      />
    ),
    cell: ({ row }) => (
      <div className="space-y-0.5">
        <p className="text-sm font-medium">
          {row.original.recipient?.display_name ??
            shortId(row.original.recipient_account_id)}
        </p>
        {row.original.recipient && (
          <p className="font-mono text-xs text-muted-foreground">
            {row.original.recipient.bank_code} -{" "}
            {row.original.recipient.masked_identifier}
          </p>
        )}
      </div>
    ),
  },
  {
    accessorKey: "status",
    header: ({ column }) => (
      <DataTableColumnHeader column={column} title={<ColumnLabel labelKey="status" />} />
    ),
    cell: ({ row }) => <StatusCell status={row.original.status} />,
    filterFn: filterByAnyOf,
  },
  {
    accessorKey: "narrative",
    header: ({ column }) => (
      <DataTableColumnHeader
        column={column}
        title={<ColumnLabel labelKey="narrative" />}
      />
    ),
    cell: ({ row }) => (
      <p className="max-w-xs truncate text-xs text-muted-foreground">
        {row.original.narrative}
      </p>
    ),
    enableSorting: false,
  },
  {
    accessorKey: "created_at",
    header: ({ column }) => (
      <DataTableColumnHeader
        column={column}
        title={<ColumnLabel labelKey="createdAt" />}
      />
    ),
    cell: ({ row }) => (
      <DateTime iso={row.original.created_at} className="text-xs tabular-nums" />
    ),
  },
  {
    id: "actions",
    header: () => <ColumnLabel labelKey="actions" />,
    cell: ({ row }) => <OpenLink reportId={row.original.id} />,
    enableSorting: false,
  },
];
