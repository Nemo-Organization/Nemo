"use client";

import { useTranslations } from "next-intl";
import { UsersIcon } from "@phosphor-icons/react/ssr";

import { StatusBadge } from "@/components/shared/display/status-badge";
import { Badge } from "@/components/ui/badge";
import { useDateTimeFormatter } from "@/hooks/use-date-formatter";
import { shortId } from "@/lib/format";
import type { SemanticTone } from "@/lib/ui/status-tones";
import type { TraceDto, TraceStatusDto } from "../../types";

const TRACE_TONE: Record<TraceStatusDto, SemanticTone> = {
  MATCHED_SCOPE: "warn",
  NO_MATCH: "muted",
  NO_REFERENCE: "muted",
};

export function TraceResultSection({ trace }: { trace: TraceDto }) {
  const t = useTranslations("operator.investigation.trace");
  const formatDateTime = useDateTimeFormatter();
  const batchLabel = trace.references[0]?.batch_label;

  return (
    <div className="space-y-3">
      <div className="flex flex-wrap items-center gap-2 text-xs text-muted-foreground">
        <StatusBadge tone={TRACE_TONE[trace.status]}>{t(`badge.${trace.status}`)}</StatusBadge>
        <span>{t(`status.${trace.status}`, { count: trace.references.length })}</span>
      </div>

      {trace.references.map((ref) => (
        <div key={`${ref.code}-${ref.batch_id}`} className="space-y-3 border p-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <p className="font-mono text-sm font-semibold break-all">{ref.code}</p>
            <StatusBadge tone="primary">{t("exact")}</StatusBadge>
          </div>
          <dl className="grid grid-cols-1 gap-3 text-sm sm:grid-cols-3">
            <div className="min-w-0">
              <dt className="text-xs text-muted-foreground">{t("batch")}</dt>
              <dd className="font-mono [overflow-wrap:anywhere]">{ref.batch_label}</dd>
            </div>
            <div className="min-w-0">
              <dt className="text-xs text-muted-foreground">{t("partner")}</dt>
              <dd className="font-mono [overflow-wrap:anywhere]">{ref.partner_name}</dd>
            </div>
            <div className="min-w-0">
              <dt className="text-xs text-muted-foreground">{t("issuedAt")}</dt>
              <dd>{formatDateTime(ref.issued_at)}</dd>
            </div>
          </dl>
        </div>
      ))}

      {batchLabel && (
        <>
          <div className="space-y-2 border p-4">
            <p className="text-sm font-medium">{t("access", { batch: batchLabel })}</p>
            {trace.access_events.length === 0 ? (
              <p className="text-xs text-muted-foreground">{t("noAccess")}</p>
            ) : (
              <ul className="space-y-1.5">
                {trace.access_events.map((event) => (
                  <li key={event.id} className="flex flex-wrap items-center gap-2 text-xs">
                    <Badge variant="secondary" className="font-mono">
                      {t(`accessAction.${event.action}`)}
                    </Badge>
                    <span className="text-muted-foreground">
                      {event.partner_name ?? shortId(event.partner_id)},{" "}
                      {formatDateTime(event.occurred_at)}
                      {event.before_report && ` (${t("beforeReport")})`}
                    </span>
                  </li>
                ))}
              </ul>
            )}
          </div>
          <p className="flex items-center gap-2 text-sm">
            <UsersIcon className="size-4 shrink-0 text-muted-foreground" aria-hidden />
            {t("candidates", {
              count: trace.candidate_customer_count,
              batch: batchLabel,
            })}
          </p>
        </>
      )}
    </div>
  );
}
