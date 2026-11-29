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
  return <span className="tabular-nums">{formatVnd(amount, locale)}</span>;
}

function StatusCell({ status }: { status: OpsTransferStatusDto }) {
  const t = useTranslations("operator.holds.status");
  return <StatusBadge tone={TRANSFER_STATUS_TONE[status]}>{t(status)}</StatusBadge>;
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
      <span className="font-mono text-xs">{shortId(row.original.id)}</span>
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
