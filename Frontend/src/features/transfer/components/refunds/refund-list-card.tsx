"use client";

import { useLocale, useTranslations } from "next-intl";

import { StatusBadge } from "@/components/shared/display/status-badge";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { useDateTimeFormatter } from "@/hooks/use-date-formatter";
import { formatVnd } from "@/lib/format";
import type { OrderDto } from "../../types/transfer.types";

export function RefundListCard({ orders }: { orders: OrderDto[] }) {
  const t = useTranslations("transfer.refund");
  const locale = useLocale();
  const formatDateTime = useDateTimeFormatter();

  const refundOrders = orders.filter((o) => o.refund !== null);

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
        {refundOrders.map((order) => {
          const refund = order.refund!;
          return (
            <div key={refund.id} className="flex items-start justify-between gap-3 border p-4">
              <div className="space-y-1">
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
    </Card>
  );
}
