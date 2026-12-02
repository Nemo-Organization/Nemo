"use client";

import { useLocale, useTranslations } from "next-intl";
import { m } from "motion/react";

import type { OfficialFactsDto } from "@/lib/api/types";
import { formatVnd } from "@/lib/format";
import { itemVariants } from "@/lib/ui/motion";

export function OfficialFactsBox({ facts }: { facts: OfficialFactsDto }) {
  const t = useTranslations("transfer.analysis");
  const tRefund = useTranslations("transfer.refund");
  const locale = useLocale();

  const hasFacts =
    Boolean(facts.order_reference) ||
    (facts.order_amount_vnd !== null && facts.order_amount_vnd !== undefined) ||
    facts.refund_amount_vnd !== null ||
    facts.transfer_amount_vnd !== null ||
    facts.return_fee_vnd !== null;

  if (!hasFacts) return null;

  return (
    <m.div
      variants={itemVariants}
      className="space-y-1 border border-brand-sky/55 bg-brand-sky/12 p-3"
    >
      <p className="text-xs font-semibold text-primary dark:text-brand-sky">
        {t("officialFacts")}
        {facts.order_reference ? ` - ${facts.order_reference}` : ""}
      </p>
      {facts.order_amount_vnd !== null && facts.order_amount_vnd !== undefined && (
        <p className="text-xs">
          {t("orderAmount", { amount: formatVnd(facts.order_amount_vnd, locale) })}
        </p>
      )}
      {facts.refund_amount_vnd !== null && (
        <p className="text-xs">
          {t("refundSummary", {
            amount: formatVnd(facts.refund_amount_vnd, locale),
            status:
              facts.refund_status === "UNKNOWN"
                ? t("actions.UNKNOWN")
                : tRefund(`status.${facts.refund_status}`),
          })}
        </p>
      )}
      {facts.transfer_amount_vnd !== null && (
        <p className="text-xs">
          {t("transferSummary", {
            amount: formatVnd(facts.transfer_amount_vnd, locale),
            direction: t(`directions.${facts.direction}`),
          })}
        </p>
      )}
      <p className="text-xs">
        {t("orderFee", {
          fee:
            facts.return_fee_vnd === null
              ? t("feeUnknown")
              : facts.return_fee_vnd === 0
                ? t("feeZero")
                : formatVnd(facts.return_fee_vnd, locale),
        })}
      </p>
    </m.div>
  );
}
