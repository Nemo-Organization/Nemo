"use client";

import { useLocale, useTranslations } from "next-intl";
import type { ColumnDef } from "@tanstack/react-table";

import { DataTableColumnHeader } from "@/components/data-table/data-table-column-header";
import type { DataTableFeatures } from "@/components/data-table/data-table-features";
import { DateTime } from "@/components/shared/display/date-time";
import { StatusBadge } from "@/components/shared/display/status-badge";
import { buttonVariants } from "@/components/ui/button";
import { operatorHoldRoute } from "@/config/routes";
import { Link } from "@/i18n/navigation";
import { formatVnd, shortId } from "@/lib/format";
import { TRANSFER_STATUS_TONE } from "@/lib/ui/status-tones";
import { filterByAnyOf } from "../../lib/queue-filters";
import type {
  OpsHoldTransferDto,
  OpsTransferStatusDto,
} from "../../types";

type ColumnLabelKey = "id" | "customer" | "amount" | "status" | "deadline" | "actions";

function ColumnLabel({ labelKey }: { labelKey: ColumnLabelKey }) {
  const t = useTranslations("operator.holds.columns");
  return t(labelKey);
}

function AmountCell({ amount }: { amount: number }) {
  const locale = useLocale();
  return <span className="whitespace-nowrap tabular-nums">{formatVnd(amount, locale)}</span>;
}

function StatusCell({ status }: { status: OpsTransferStatusDto }) {
  const t = useTranslations("operator.holds.status");
  return (
    <StatusBadge
      tone={TRANSFER_STATUS_TONE[status]}
      className="h-auto min-h-5 max-w-full max-lg:whitespace-normal"
    >
      {t(status)}
    </StatusBadge>
  );
}

function OpenLink({ holdId }: { holdId: string }) {
  const t = useTranslations("operator.holds");
  return (
    <Link
      href={operatorHoldRoute(holdId)}
      className={buttonVariants({ variant: "outline", size: "sm" })}
    >
      {t("open")}
    </Link>
  );
}

export const holdColumns: ColumnDef<DataTableFeatures, OpsHoldTransferDto>[] = [
  {
    accessorKey: "id",
    header: ({ column }) => (
      <DataTableColumnHeader column={column} title={<ColumnLabel labelKey="id" />} />
    ),
    cell: ({ row }) => (
      <>
        <Link
          href={operatorHoldRoute(row.original.id)}
          className="inline-flex min-h-11 flex-col items-start justify-center gap-0.5 py-1 text-primary lg:hidden"
        >
          <span className="whitespace-nowrap font-mono text-xs underline">{shortId(row.original.id)}</span>
          {row.original.customer_name && <span>{row.original.customer_name}</span>}
        </Link>
        <span className="hidden font-mono text-xs lg:inline">{shortId(row.original.id)}</span>
      </>
    ),
  },
  {
    id: "customer",
    accessorFn: (row) => row.customer_name ?? shortId(row.sender_account_id),
    header: ({ column }) => (
      <DataTableColumnHeader
        column={column}
        title={<ColumnLabel labelKey="customer" />}
      />
    ),
  },
  {
    accessorKey: "amount_vnd",
    header: ({ column }) => (
      <DataTableColumnHeader column={column} title={<ColumnLabel labelKey="amount" />} />
    ),
    cell: ({ row }) => <AmountCell amount={row.original.amount_vnd} />,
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
    accessorKey: "expires_at",
    header: ({ column }) => (
      <DataTableColumnHeader
        column={column}
        title={<ColumnLabel labelKey="deadline" />}
      />
    ),
    cell: ({ row }) => (
      <DateTime iso={row.original.expires_at} className="text-xs tabular-nums" />
    ),
  },
  {
    id: "actions",
    header: () => <ColumnLabel labelKey="actions" />,
    cell: ({ row }) => <OpenLink holdId={row.original.id} />,
    enableSorting: false,
  },
];
