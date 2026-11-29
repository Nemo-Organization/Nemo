"use client";

import { useTranslations } from "next-intl";
import {
  type ColumnDef,
  type ReactTable,
  type RowData,
  useTable,
} from "@tanstack/react-table";

import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { cn } from "@/lib/utils";
import {
  dataTableFeatures,
  type DataTableFeatures,
} from "./data-table-features";
import { DataTablePagination } from "./data-table-pagination";

type DataTableProps<TData extends RowData> = {
  columns: ColumnDef<DataTableFeatures, TData>[];
  data: TData[];
  compactColumns?: Readonly<Partial<Record<string, string>>>;
  renderToolbar?: (
    table: ReactTable<DataTableFeatures, TData>,
  ) => React.ReactNode;
};

export function DataTable<TData extends RowData>({
  columns,
  data,
  compactColumns,
  renderToolbar,
}: DataTableProps<TData>) {
  const t = useTranslations("data-table");
  const table = useTable({ features: dataTableFeatures, columns, data });
  const compactClass = (id: string) =>
    compactColumns && (compactColumns[id] ?? "max-lg:hidden");

  return (
    <div className="space-y-4">
      {renderToolbar?.(table)}
      <div className="border bg-card shadow-2xs">
        <Table data-compact={compactColumns && ""} className={compactColumns && "max-lg:table-fixed"}>
          <TableHeader>
            {table.getHeaderGroups().map((headerGroup) => (
              <TableRow key={headerGroup.id}>
                {headerGroup.headers.map((header) => (
                  <TableHead
                    key={header.id}
                    className={cn(
                      compactColumns &&
                        "max-lg:[&_button]:ml-0 max-lg:[&_button]:min-h-11 max-lg:[&_button]:max-w-full max-lg:[&_button]:gap-1 max-lg:[&_button]:px-0 max-lg:[&_button]:whitespace-normal",
                      compactClass(header.column.id),
                    )}
                  >
                    {header.isPlaceholder ? null : (
                      <table.FlexRender header={header} />
                    )}
                  </TableHead>
                ))}
              </TableRow>
            ))}
          </TableHeader>
          <TableBody>
            {table.getRowModel().rows.length ? (
              table.getRowModel().rows.map((row) => (
                <TableRow key={row.id}>
                  {row.getVisibleCells().map((cell) => (
                    <TableCell
                      key={cell.id}
                      className={cn(
                        compactColumns && "max-lg:whitespace-normal max-lg:[overflow-wrap:anywhere]",
                        compactClass(cell.column.id),
                      )}
                    >
                      <table.FlexRender cell={cell} />
                    </TableCell>
                  ))}
                </TableRow>
              ))
            ) : (
              <TableRow>
                <TableCell colSpan={columns.length} className="h-24 text-center">
                  {t("noResults")}
                </TableCell>
              </TableRow>
            )}
          </TableBody>
        </Table>
      </div>
      <DataTablePagination table={table} />
    </div>
  );
}
