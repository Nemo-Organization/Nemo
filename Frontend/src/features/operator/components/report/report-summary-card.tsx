"use client";

import { useTranslations } from "next-intl";

import { Card, CardContent } from "@/components/ui/card";
import { useDateTimeFormatter } from "@/hooks/use-date-formatter";
import { shortId } from "@/lib/format";
import type {
  OpsActorDto,
  OpsRecipientDto,
  OpsReportStatusDto,
} from "../../types";
import { ReportStatusBadge } from "./report-status-badge";

export function ReportSummaryCard({
  recipient,
  reporter,
  status,
  createdAt,
}: {
  recipient: OpsRecipientDto;
  reporter: OpsActorDto | null;
  status: OpsReportStatusDto;
  createdAt: string;
}) {
  const t = useTranslations("operator.reports.fields");
  const formatDateTime = useDateTimeFormatter();

  return (
    <Card>
      <CardContent>
        <dl className="grid grid-cols-1 gap-4 text-sm sm:grid-cols-2 lg:grid-cols-4">
          <div className="min-w-0 space-y-0.5">
            <dt className="text-xs text-muted-foreground">{t("recipient")}</dt>
            <dd className="font-medium [overflow-wrap:anywhere]">
              {recipient.display_name} - {recipient.bank_code} {recipient.masked_identifier}
            </dd>
          </div>
          <div className="min-w-0 space-y-0.5">
            <dt className="text-xs text-muted-foreground">{t("reporter")}</dt>
            <dd className="font-medium [overflow-wrap:anywhere]">
              {reporter ? (
                <>
                  {reporter.display_name}{" "}
                  <span className="font-mono text-xs font-normal text-muted-foreground">
                    ({shortId(reporter.id)})
                  </span>
                </>
              ) : (
                "-"
              )}
            </dd>
          </div>
          <div className="min-w-0 space-y-0.5">
            <dt className="text-xs text-muted-foreground">{t("status")}</dt>
            <dd>
              <ReportStatusBadge status={status} />
            </dd>
          </div>
          <div className="min-w-0 space-y-0.5">
            <dt className="text-xs text-muted-foreground">{t("createdAt")}</dt>
            <dd className="font-medium">{formatDateTime(createdAt)}</dd>
          </div>
        </dl>
      </CardContent>
    </Card>
  );
}
