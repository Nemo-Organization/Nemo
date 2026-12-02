"use client";

import { useState } from "react";
import { useTranslations } from "next-intl";
import { ArrowClockwiseIcon } from "@phosphor-icons/react/ssr";

import { CustomPagination } from "@/components/shared/display/custom-pagination";
import { StatusBadge } from "@/components/shared/display/status-badge";
import { QueryErrorState } from "@/components/shared/feedback/query-error-state";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardAction,
  CardContent,
  CardDescription,
  CardFooter,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { operatorHoldRoute, operatorReportRoute } from "@/config/routes";
import { useDateTimeFormatter } from "@/hooks/use-date-formatter";
import { Link } from "@/i18n/navigation";
import { shortId } from "@/lib/format";
import type { SemanticTone } from "@/lib/ui/status-tones";
import { cn } from "@/lib/utils";
import { useOpsAuditEventsQuery } from "../../hooks/use-operator-queries";

const AUDIT_PAGE_SIZE = 10;

const AUDIT_EVENT_KEYS = [
  "REPORT_CREATED",
  "REPORT_REVIEWED",
  "RESTRICTION_CREATED",
  "RESTRICTION_REVOKED",
  "NOTICES_PUBLISHED",
  "NOTICE_READ",
  "TRANSFER_SUCCEEDED",
  "TRANSFER_HELD",
  "TRANSFER_CANCELED",
  "TRANSFER_APPROVED",
  "TRANSFER_REJECTED",
  "TRANSFER_EXPIRED",
  "REFUND_SETTLED",
  "JUDGE_REFUND_SETTLED",
  "AI_MODEL_REQUEST_RESERVED",
  "AI_RUNS_TIMED_OUT",
  "SANDBOX_CLEANUP_FAILED",
] as const;

type AuditEventKey = (typeof AUDIT_EVENT_KEYS)[number];
const KNOWN_AUDIT_EVENTS = new Set<string>(AUDIT_EVENT_KEYS);

function isKnownAuditEvent(value: string): value is AuditEventKey {
  return KNOWN_AUDIT_EVENTS.has(value);
}

const AUDIT_TARGET_KEYS = [
  "REPORT",
  "TRANSFER",
  "RESTRICTION",
  "NOTICE",
  "REFUND",
  "AI_RUN",
  "SANDBOX",
] as const;

type AuditTargetKey = (typeof AUDIT_TARGET_KEYS)[number];
const KNOWN_TARGET_TYPES = new Set<string>(AUDIT_TARGET_KEYS);

function isKnownTargetType(value: string): value is AuditTargetKey {
  return KNOWN_TARGET_TYPES.has(value);
}

const EVENT_TONE: Record<string, SemanticTone> = {
  TRANSFER_SUCCEEDED: "primary",
  TRANSFER_APPROVED: "primary",
  REFUND_SETTLED: "primary",
  JUDGE_REFUND_SETTLED: "primary",
  NOTICES_PUBLISHED: "primary",
  TRANSFER_HELD: "warn",
  RESTRICTION_CREATED: "warn",
  AI_RUNS_TIMED_OUT: "warn",
  TRANSFER_REJECTED: "danger",
  SANDBOX_CLEANUP_FAILED: "danger",
  REPORT_CREATED: "info",
  REPORT_REVIEWED: "info",
  NOTICE_READ: "info",
  AI_MODEL_REQUEST_RESERVED: "info",
};

export function AuditLogTab() {
  const t = useTranslations("operator.auditLog");
  const formatDateTime = useDateTimeFormatter();
  const [page, setPage] = useState(1);

  const auditQuery = useOpsAuditEventsQuery({
    limit: AUDIT_PAGE_SIZE,
    offset: (page - 1) * AUDIT_PAGE_SIZE,
  });

  if (auditQuery.isPending) {
    return (
      <div className="space-y-3" aria-busy="true">
        <Skeleton className="h-24 w-full" />
        <Skeleton className="h-64 w-full" />
      </div>
    );
  }

  if (auditQuery.isError) {
    return (
      <QueryErrorState
        error={auditQuery.error}
        onRetry={() => void auditQuery.refetch()}
      />
    );
  }

  const items = auditQuery.data.items;
  const totalPages = Math.max(1, Math.ceil(auditQuery.data.total / AUDIT_PAGE_SIZE));
  const currentPage = Math.min(page, totalPages);

  return (
    <Card>
      <CardHeader>
        <CardTitle className="text-base font-semibold">{t("title")}</CardTitle>
        <CardDescription>{t("description")}</CardDescription>
        <CardAction>
          <Button
            type="button"
            variant="outline"
            size="sm"
            disabled={auditQuery.isFetching}
            onClick={() => void auditQuery.refetch()}
          >
            <ArrowClockwiseIcon data-icon="inline-start" aria-hidden />
            {auditQuery.isFetching ? t("refreshing") : t("refresh")}
          </Button>
        </CardAction>
      </CardHeader>

      <CardContent
        className={cn(
          "space-y-2.5",
          auditQuery.isFetching && "opacity-70 transition-opacity",
        )}
      >
        {items.length === 0 && (
          <p className="text-sm text-muted-foreground">{t("empty")}</p>
        )}
        {items.map((item) => {
          const eventLabel = isKnownAuditEvent(item.event_type)
            ? t(`events.${item.event_type}.label`)
            : item.event_type;
          const eventSummary = isKnownAuditEvent(item.event_type)
            ? t(`events.${item.event_type}.summary`)
            : item.summary;
          const targetLabel = isKnownTargetType(item.target_type)
            ? t(`targetType.${item.target_type}`)
            : item.target_type;
          const targetHref =
            item.target_id && item.target_type === "REPORT"
              ? operatorReportRoute(item.target_id)
              : item.target_id && item.target_type === "TRANSFER"
                ? operatorHoldRoute(item.target_id)
                : null;

          return (
            <div key={item.id} className="space-y-1.5 border p-3.5 text-sm">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex flex-wrap items-center gap-2">
                  <StatusBadge tone={EVENT_TONE[item.event_type] ?? "muted"}>
                    {eventLabel}
                  </StatusBadge>
                  <Badge variant="outline" className="text-[11px]">
                    {t(`actorKind.${item.actor_kind}`)}
                  </Badge>
                  {item.actor_id && (
                    <span className="font-mono text-xs text-muted-foreground">
                      {shortId(item.actor_id)}
                    </span>
                  )}
                </div>
                <span className="text-xs text-muted-foreground tabular-nums">
                  {formatDateTime(item.created_at)}
                </span>
              </div>

              <p className="text-sm [overflow-wrap:anywhere]">{eventSummary}</p>

              <div className="flex flex-wrap items-center gap-1.5 text-xs text-muted-foreground">
                <span>{t("target", { type: targetLabel })}</span>
                {item.target_id &&
                  (targetHref ? (
                    <Link
                      href={targetHref}
                      className="font-mono text-foreground underline underline-offset-2 hover:text-primary"
                    >
                      {shortId(item.target_id)}
                    </Link>
                  ) : (
                    <span className="font-mono">{shortId(item.target_id)}</span>
                  ))}
              </div>
            </div>
          );
        })}
      </CardContent>

      {totalPages > 1 && (
        <CardFooter>
          <CustomPagination
            page={currentPage}
            totalPages={totalPages}
            disabled={auditQuery.isFetching}
            onPageChange={(nextPage) =>
              setPage(Math.min(Math.max(1, nextPage), totalPages))
            }
          />
        </CardFooter>
      )}
    </Card>
  );
}
