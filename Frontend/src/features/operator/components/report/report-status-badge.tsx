"use client";

import { useTranslations } from "next-intl";

import { StatusBadge } from "@/components/shared/display/status-badge";
import { REPORT_STATUS_TONE } from "@/lib/ui/status-tones";
import type { OpsReportStatusDto } from "../../types";

export function ReportStatusBadge({
  status,
  className,
}: {
  status: OpsReportStatusDto;
  className?: string;
}) {
  const t = useTranslations("operator.reports.status");
  return (
    <StatusBadge tone={REPORT_STATUS_TONE[status]} className={className}>
      {t(status)}
    </StatusBadge>
  );
}
