"use client";

import { useState } from "react";
import { useTranslations } from "next-intl";
import { ArrowClockwiseIcon } from "@phosphor-icons/react/ssr";
import { toast } from "sonner";

import { CustomPagination } from "@/components/shared/display/custom-pagination";
import { StatusBadge } from "@/components/shared/display/status-badge";
import { QueryErrorState } from "@/components/shared/feedback/query-error-state";
import { FormField } from "@/components/shared/forms/form-field";
import { Button, buttonVariants } from "@/components/ui/button";
import {
  Card,
  CardAction,
  CardContent,
  CardDescription,
  CardFooter,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import {
  Dialog,
  DialogClose,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Skeleton } from "@/components/ui/skeleton";
import { Textarea } from "@/components/ui/textarea";
import { operatorReportRoute } from "@/config/routes";
import { useApiErrorToast } from "@/hooks/use-api-error-toast";
import { useDateTimeFormatter } from "@/hooks/use-date-formatter";
import { Link } from "@/i18n/navigation";
import { shortId } from "@/lib/format";
import type { SemanticTone } from "@/lib/ui/status-tones";
import { cn } from "@/lib/utils";
import { useRevokeOpsRestrictionMutation } from "../../hooks/use-operator-mutations";
import { useOpsRestrictionsQuery } from "../../hooks/use-operator-queries";
import type { RestrictionDto, RestrictionStatusDto } from "../../types";

const RESTRICTIONS_PAGE_SIZE = 5;

const STATUS_TONE: Record<RestrictionStatusDto, SemanticTone> = {
  ACTIVE: "primary",
  REVOKED: "muted",
  EXPIRED: "muted",
};

export function RestrictionsQueueTab() {
  const t = useTranslations("operator.restrictionsQueue");
  const tDecision = useTranslations("operator.decision");
  const formatDateTime = useDateTimeFormatter();
  const notifyError = useApiErrorToast();

  const [page, setPage] = useState(1);
  const [revokeTarget, setRevokeTarget] = useState<RestrictionDto | null>(null);
  const [revokeReason, setRevokeReason] = useState("");
  const [reasonMissing, setReasonMissing] = useState(false);

  const restrictionsQuery = useOpsRestrictionsQuery({
    limit: RESTRICTIONS_PAGE_SIZE,
    offset: (page - 1) * RESTRICTIONS_PAGE_SIZE,
  });
  const revokeMutation = useRevokeOpsRestrictionMutation();

  if (restrictionsQuery.isPending) {
    return (
      <div className="space-y-3" aria-busy="true">
        <Skeleton className="h-24 w-full" />
        <Skeleton className="h-48 w-full" />
      </div>
    );
  }

  if (restrictionsQuery.isError) {
    return (
      <QueryErrorState
        error={restrictionsQuery.error}
        onRetry={() => void restrictionsQuery.refetch()}
      />
    );
  }

  const items = restrictionsQuery.data.items;
  const totalPages = Math.max(
    1,
    Math.ceil(restrictionsQuery.data.total / RESTRICTIONS_PAGE_SIZE),
  );
  const currentPage = Math.min(page, totalPages);

  const openRevokeDialog = (item: RestrictionDto) => {
    setRevokeTarget(item);
    setRevokeReason("");
    setReasonMissing(false);
  };

  const handleConfirmRevoke = async () => {
    if (!revokeTarget) return;
    if (!revokeReason.trim()) {
      setReasonMissing(true);
      return;
    }
    try {
      await revokeMutation.mutateAsync({
        restrictionId: revokeTarget.id,
        payload: { reason: revokeReason.trim() },
      });
      toast.success(tDecision("revoked"));
      setRevokeTarget(null);
      setRevokeReason("");
      setReasonMissing(false);
    } catch (error) {
      notifyError(error);
    }
  };

  return (
    <>
      <Card>
        <CardHeader>
          <CardTitle className="text-base font-semibold">{t("title")}</CardTitle>
          <CardDescription>{t("description")}</CardDescription>
          <CardAction>
            <Button
              type="button"
              variant="outline"
              size="sm"
              disabled={restrictionsQuery.isFetching}
              onClick={() => void restrictionsQuery.refetch()}
            >
              <ArrowClockwiseIcon data-icon="inline-start" aria-hidden />
              {restrictionsQuery.isFetching ? t("refreshing") : t("refresh")}
            </Button>
          </CardAction>
        </CardHeader>

        <CardContent
          className={cn(
            "space-y-3",
            restrictionsQuery.isFetching && "opacity-70 transition-opacity",
          )}
        >
          {items.length === 0 && (
            <p className="text-sm text-muted-foreground">{t("empty")}</p>
          )}
          {items.map((item) => (
            <div key={item.id} className="space-y-2.5 border p-4 text-sm">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex flex-wrap items-center gap-2">
                  <StatusBadge tone={item.action === "HOLD" ? "danger" : "warn"}>
                    {tDecision(`actionLabel.${item.action}`)}
                  </StatusBadge>
                  <StatusBadge tone={STATUS_TONE[item.status]}>
                    {tDecision(`historyStatus.${item.status}`)}
                  </StatusBadge>
                  <span className="font-mono text-xs text-muted-foreground">
                    {t("recipient", { id: shortId(item.recipient_account_id) })}
                  </span>
                </div>
                <span className="text-xs text-muted-foreground tabular-nums">
                  {formatDateTime(item.created_at)}
                </span>
              </div>

              <p className="[overflow-wrap:anywhere]">{item.reason}</p>

              <p className="text-xs text-muted-foreground">
                {[
                  tDecision("metaCreated", {
                    createdAt: formatDateTime(item.created_at, { dateStyle: "medium" }),
                    by: item.created_by_name ?? shortId(item.created_by),
                  }),
                  tDecision("metaExpires", {
                    expiresAt: formatDateTime(item.expires_at, { dateStyle: "medium" }),
                  }),
                ].join(" | ")}
              </p>

              {item.revoked_at && (
                <p className="text-xs text-muted-foreground [overflow-wrap:anywhere]">
                  {tDecision("revokedLine", {
                    by:
                      item.revoked_by_name ??
                      (item.revoked_by ? shortId(item.revoked_by) : t("operatorFallback")),
                    reason: item.revocation_reason ?? "-",
                  })}
                </p>
              )}

              <div className="flex flex-wrap items-center justify-between gap-2 pt-1">
                <div className="flex flex-wrap items-center gap-1.5 text-xs">
                  {item.evidence_report_ids.length > 0 && (
                    <>
                      <span className="text-muted-foreground">{t("evidenceReports")}</span>
                      {item.evidence_report_ids.map((reportId) => (
                        <Link
                          key={reportId}
                          href={operatorReportRoute(reportId)}
                          className={cn(
                            buttonVariants({ variant: "outline", size: "xs" }),
                            "font-mono",
                          )}
                        >
                          {shortId(reportId)}
                        </Link>
                      ))}
                    </>
                  )}
                </div>

                {item.status === "ACTIVE" && (
                  <Button
                    type="button"
                    size="sm"
                    variant="outline"
                    disabled={revokeMutation.isPending}
                    className="text-destructive hover:text-destructive"
                    onClick={() => openRevokeDialog(item)}
                  >
                    {tDecision("revoke")}
                  </Button>
                )}
              </div>
            </div>
          ))}
        </CardContent>

        {totalPages > 1 && (
          <CardFooter>
            <CustomPagination
              page={currentPage}
              totalPages={totalPages}
              disabled={restrictionsQuery.isFetching}
              onPageChange={(nextPage) =>
                setPage(Math.min(Math.max(1, nextPage), totalPages))
              }
            />
          </CardFooter>
        )}
      </Card>

      <Dialog
        open={Boolean(revokeTarget)}
        onOpenChange={(open) => {
          if (!open) setRevokeTarget(null);
        }}
      >
        <DialogContent className="sm:max-w-md">
          <DialogHeader>
            <DialogTitle className="text-base font-semibold">
              {tDecision("revoke")}
            </DialogTitle>
            <DialogDescription>
              {revokeTarget
                ? t("revokeDialogDescription", {
                    id: shortId(revokeTarget.recipient_account_id),
                  })
                : ""}
            </DialogDescription>
          </DialogHeader>

          <FormField
            htmlFor="queue-revoke-reason"
            label={tDecision("revokeReason")}
            error={reasonMissing ? tDecision("reasonRequired") : undefined}
          >
            <Textarea
              id="queue-revoke-reason"
              rows={3}
              value={revokeReason}
              disabled={revokeMutation.isPending}
              onChange={(e) => {
                setRevokeReason(e.target.value);
                if (reasonMissing) setReasonMissing(false);
              }}
              placeholder={tDecision("revokeReasonPlaceholder")}
              aria-invalid={reasonMissing}
              className="bg-card p-3 text-sm md:text-sm"
            />
          </FormField>

          <DialogFooter>
            <DialogClose
              render={<Button variant="outline" disabled={revokeMutation.isPending} />}
            >
              {tDecision("cancel")}
            </DialogClose>
            <Button
              variant="destructive"
              disabled={revokeMutation.isPending}
              onClick={() => void handleConfirmRevoke()}
            >
              {revokeMutation.isPending
                ? tDecision("revoking")
                : tDecision("confirmRevoke")}
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </>
  );
}
