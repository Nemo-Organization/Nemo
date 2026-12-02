"use client";

import type { ReactTable, RowData } from "@tanstack/react-table";

import { CustomPagination } from "@/components/shared/display/custom-pagination";
import type { DataTableFeatures } from "./data-table-features";

export function DataTablePagination<TData extends RowData>({
  table,
}: {
  table: ReactTable<DataTableFeatures, TData>;
}) {
  const { pageIndex } = table.state.pagination;
  const pageCount = table.getPageCount();

  return (
    <CustomPagination
      page={pageIndex + 1}
      totalPages={pageCount}
      onPageChange={(nextPage) => table.setPageIndex(nextPage - 1)}
      className="px-1 sm:px-2"
    />
  );
}
