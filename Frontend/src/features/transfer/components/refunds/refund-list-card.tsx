"use client";

import { useState } from "react";
import { useLocale, useTranslations } from "next-intl";

import { CustomPagination } from "@/components/shared/display/custom-pagination";
import { StatusBadge } from "@/components/shared/display/status-badge";
import {
  Card,
  CardContent,
  CardDescription,
  CardFooter,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { useDateTimeFormatter } from "@/hooks/use-date-formatter";
import { formatVnd } from "@/lib/format";
import type { OrderDto } from "../../types/transfer.types";

const REFUNDS_PAGE_SIZE = 5;

export function RefundListCard({ orders }: { orders: OrderDto[] }) {
  const t = useTranslations("transfer.refund");
  const locale = useLocale();
  const formatDateTime = useDateTimeFormatter();
  const [page, setPage] = useState(1);

  const refundOrders = orders.filter((o) => o.refund !== null);
  const totalPages = Math.max(1, Math.ceil(refundOrders.length / REFUNDS_PAGE_SIZE));
  const currentPage = Math.min(page, totalPages);
  const pagedRefundOrders = refundOrders.slice(
    (currentPage - 1) * REFUNDS_PAGE_SIZE,
    currentPage * REFUNDS_PAGE_SIZE,
  );

  return (
    <Card>
      <CardHeader>
        <CardTitle className="text-base font-semibold">{t("title")}</CardTitle>
        <CardDescription>{t("description")}</CardDescription>
      </CardHeader>
      <CardContent className="space-y-3">
        {refundOrders.length === 0 && (
          <p className="text-sm text-muted-foreground">{t("empty")}</p>
        )}
        {pagedRefundOrders.map((order) => {
          const refund = order.refund!;
          return (
            <div
              key={refund.id}
              className="flex flex-col gap-2.5 border p-4 sm:flex-row sm:items-start sm:justify-between sm:gap-3"
            >
              <div className="min-w-0 space-y-1">
                <p className="text-sm font-medium">
                  {order.order_reference} - {order.merchant_name}
                </p>
                <p className="text-xs text-muted-foreground tabular-nums">
                  {t("refundAmount", { amount: formatVnd(refund.amount_vnd, locale) })}
                  {` | ${t("orderAmount", { amount: formatVnd(order.original_amount_vnd, locale) })}`}
                </p>
                {order.return_fee_vnd !== null && (
                  <p className="text-xs text-muted-foreground">
                    {t("feeLabel", {
                      fee:
                        order.return_fee_vnd === 0
                          ? t("feeZero")
                          : formatVnd(order.return_fee_vnd, locale),
                    })}
                  </p>
                )}
                {refund.settled_at && (
                  <p className="text-xs text-muted-foreground">
                    {t("settledAt", { date: formatDateTime(refund.settled_at) })}
                  </p>
                )}
              </div>
              <StatusBadge tone={refund.status === "SETTLED" ? "primary" : "info"}>
                {t(`status.${refund.status}`)}
              </StatusBadge>
            </div>
          );
        })}
      </CardContent>
      {totalPages > 1 && (
        <CardFooter>
          <CustomPagination
            page={currentPage}
            totalPages={totalPages}
            onPageChange={(nextPage) => setPage(Math.min(Math.max(1, nextPage), totalPages))}
          />
        </CardFooter>
      )}
    </Card>
  );
}
