"use client";

import { useTranslations } from "next-intl";

import { StatusBadge } from "@/components/shared/display/status-badge";
import { REPORT_STATUS_TONE } from "@/lib/ui/status-tones";
import type { OpsReportStatusDto } from "../../types";

// "RECEIVED - New". Set withLabel={false} for the code only.
export function ReportStatusBadge({
  status,
  withLabel = true,
  className,
}: {
  status: OpsReportStatusDto;
  withLabel?: boolean;
  className?: string;
}) {
  const t = useTranslations("operator.reports.status");
  return (
    <StatusBadge tone={REPORT_STATUS_TONE[status]} className={className}>
      {status}
      {withLabel && ` - ${t(status)}`}
    </StatusBadge>
  );
}
