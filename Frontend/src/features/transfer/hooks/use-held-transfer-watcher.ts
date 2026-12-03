"use client";

import { createElement, useEffect, useRef } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { useLocale, useTranslations } from "next-intl";
import { toast } from "sonner";

import { RingingBellIcon } from "@/components/shared/feedback/ringing-bell-icon";
import { formatVnd } from "@/lib/format";
import type { TransferDto, TransferStatusDto } from "../types/transfer.types";
import { transferQueryKeys, useTransfersQuery } from "./use-transfer-queries";

const HOLD_POLL_INTERVAL_MS = 5_000;

// Polls outgoing transfers every 5s only while at least one transfer is RISK_HELD,
// then notifies the customer and refreshes balances once an operator decides.
export function useHeldTransferWatcher({
  onSyncTransfer,
  onOpenApproved,
}: {
  onSyncTransfer: (transfer: TransferDto) => void;
  onOpenApproved: (transfer: TransferDto) => void;
}) {
  const t = useTranslations("transfer.risk");
  const locale = useLocale();
  const queryClient = useQueryClient();
  const previousStatusesRef = useRef<Map<string, TransferStatusDto> | null>(null);

  const outgoingQuery = useTransfersQuery(
    { limit: 50, direction: "OUTGOING" },
    true,
    {
      refetchInterval: (query) =>
        query.state.data?.items.some((item) => item.status === "RISK_HELD")
          ? HOLD_POLL_INTERVAL_MS
          : false,
    },
  );

  const items = outgoingQuery.data?.items;

  useEffect(() => {
    if (!items) return;

    const nextStatuses = new Map<string, TransferStatusDto>(
      items.map((item) => [item.id, item.status]),
    );
    const prevStatuses = previousStatusesRef.current;
    previousStatusesRef.current = nextStatuses;

    if (!prevStatuses) return;

    let balanceChanged = false;

    for (const transfer of items) {
      if (prevStatuses.get(transfer.id) !== "RISK_HELD") continue;
      if (transfer.status === "RISK_HELD") continue;

      const recipient = transfer.recipient.display_name;
      const amount = formatVnd(transfer.amount_vnd, locale);

      if (transfer.status === "READY") {
        balanceChanged = true;
        onSyncTransfer(transfer);
        toast.success(t("holdApprovedToast", { recipient, amount }), {
          icon: createElement(RingingBellIcon),
          action: {
            label: t("holdApprovedAction"),
            onClick: () => onOpenApproved(transfer),
          },
        });
      } else if (transfer.status === "REJECTED") {
        balanceChanged = true;
        onSyncTransfer(transfer);
        toast.error(t("holdRejectedToast", { recipient, amount }));
      } else if (transfer.status === "EXPIRED") {
        balanceChanged = true;
        onSyncTransfer(transfer);
        toast.warning(t("holdExpiredToast", { recipient, amount }));
      }
    }

    if (balanceChanged) {
      void queryClient.invalidateQueries({ queryKey: transferQueryKeys.me() });
    }
  }, [items, locale, onOpenApproved, onSyncTransfer, queryClient, t]);
}
