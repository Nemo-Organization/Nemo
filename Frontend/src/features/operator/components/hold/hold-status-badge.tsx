"use client";

import { useTranslations } from "next-intl";

import { StatusBadge } from "@/components/shared/display/status-badge";
import { TRANSFER_STATUS_TONE } from "@/lib/ui/status-tones";
import type { OpsTransferStatusDto } from "../../types";

export function HoldStatusBadge({ status }: { status: OpsTransferStatusDto }) {
  const t = useTranslations("operator.holds.status");
  return (
    <StatusBadge tone={TRANSFER_STATUS_TONE[status]}>
      {status} - {t(status)}
    </StatusBadge>
  );
}
