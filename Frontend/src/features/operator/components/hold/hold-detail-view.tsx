"use client";

import { useLocale, useTranslations } from "next-intl";
import { toast } from "sonner";

import { PageContainer } from "@/components/layout/page-container";
import { PageHeader } from "@/components/layout/page-header";
import { BackLink } from "@/components/layout/back-link";
import { QueryErrorState } from "@/components/shared/feedback/query-error-state";
import { SessionGate } from "@/components/shared/providers/session-gate";
import { Card, CardContent } from "@/components/ui/card";
import { ROUTES } from "@/config/routes";
import { useApiErrorToast } from "@/hooks/use-api-error-toast";
import { useDateTimeFormatter } from "@/hooks/use-date-formatter";
import { formatTransferRef, formatVnd, shortId } from "@/lib/format";
import { cn } from "@/lib/utils";
import {
  useReviewOpsHoldMutation,
  useRevokeOpsRestrictionMutation,
} from "../../hooks/use-operator-mutations";
import { useOpsHoldQuery } from "../../hooks/use-operator-queries";
import { RecipientRestrictionCard } from "../restriction/recipient-restriction-card";
import { DetailSkeleton } from "../shared/detail-skeleton";
import { EvidenceCard } from "../shared/evidence-card";
import { HoldDecisionCard } from "./hold-decision-card";
import { HoldSignalBoxes } from "./hold-signal-boxes";
import { HoldStatusBadge } from "./hold-status-badge";

export function HoldDetailView({ holdId }: { holdId: string }) {
  return (
    <SessionGate role="OPERATOR">
      <HoldDetailContent holdId={holdId} />
    </SessionGate>
  );
}

function HoldDetailContent({ holdId }: { holdId: string }) {
  const t = useTranslations("operator");
  const locale = useLocale();
  const formatDateTime = useDateTimeFormatter();
  const notifyError = useApiErrorToast();

  const holdQuery = useOpsHoldQuery(holdId);
  const reviewHoldMutation = useReviewOpsHoldMutation();
  const revokeRestrictionMutation = useRevokeOpsRestrictionMutation();

  if (holdQuery.isPending) return <DetailSkeleton />;

  if (holdQuery.isError) {
    return (
      <PageContainer className="space-y-6">
        <BackLink href={{ pathname: ROUTES.operator, query: { queue: "holds" } }}>
          {t("back")}
        </BackLink>
        <QueryErrorState
          error={holdQuery.error}
          onRetry={() => void holdQuery.refetch()}
        />
      </PageContainer>
    );
  }

  const {
    transfer,
    customer,
    linked_analysis: linkedAnalysis,
    active_restriction: activeRestriction,
    restriction_history: restrictionHistory,
  } = holdQuery.data;

  const customerName =
    customer.display_name || transfer.customer_name || shortId(customer.id);

  const handleDecideHold = async (
    decision: "APPROVE" | "REJECT",
    reason: string,
  ) => {
    try {
      await reviewHoldMutation.mutateAsync({
        transferId: transfer.id,
        payload: { decision, reason },
      });
      toast.success(
        t(
          decision === "APPROVE"
            ? "holds.decision.approvedDone"
            : "holds.decision.rejectedDone",
        ),
      );
      return true;
    } catch (error) {
      notifyError(error);
      return false;
    }
  };

  const handleRevokeRestriction = async (restrictionId: string, reason: string) => {
    try {
      await revokeRestrictionMutation.mutateAsync({
        restrictionId,
        payload: { reason },
      });
      toast.success(t("decision.revoked"));
      return true;
    } catch (error) {
      notifyError(error);
      return false;
    }
  };

  const fields = [
    { label: t("holds.fields.customer"), value: customerName },
    { label: t("holds.fields.recipient"), value: transfer.recipient.display_name },
    {
      label: t("holds.fields.amount"),
      value: formatVnd(transfer.amount_vnd, locale),
      numeric: true,
    },
  ];

  return (
    <PageContainer className="space-y-6">
      <BackLink href={{ pathname: ROUTES.operator, query: { queue: "holds" } }}>
        {t("back")}
      </BackLink>

      <PageHeader
        title={t("holds.detailTitle")}
        description={t(`holds.description.${transfer.status}`, {
          transferId: formatTransferRef(transfer.id),
        })}
      />

      <Card>
        <CardContent>
          <dl className="grid grid-cols-1 gap-4 text-sm min-[420px]:grid-cols-2 sm:grid-cols-3 lg:grid-cols-5">
            {fields.map((field) => (
              <div key={field.label} className="min-w-0 space-y-0.5">
                <dt className="text-xs text-muted-foreground">{field.label}</dt>
                <dd
                  className={cn(
                    "font-medium [overflow-wrap:anywhere]",
                    field.numeric && "tabular-nums",
                  )}
                >
                  {field.value}
                </dd>
              </div>
            ))}
            <div className="min-w-0 space-y-0.5">
              <dt className="text-xs text-muted-foreground">{t("holds.fields.status")}</dt>
              <dd>
                <HoldStatusBadge status={transfer.status} />
              </dd>
            </div>
            <div className="min-w-0 space-y-0.5 min-[420px]:col-span-2 sm:col-span-1">
              <dt className="text-xs text-muted-foreground">{t("holds.fields.deadline")}</dt>
              <dd className="font-medium">{formatDateTime(transfer.expires_at)}</dd>
            </div>
          </dl>
        </CardContent>
      </Card>

      <div className="space-y-4">
        <HoldSignalBoxes
          assessment={transfer.assessment}
          activeRestriction={activeRestriction}
        />
        <div className="grid grid-cols-1 items-start gap-4 lg:grid-cols-2">
          <div className="space-y-4">
            <HoldDecisionCard
              transfer={transfer}
              customerName={customerName}
              isPending={reviewHoldMutation.isPending}
              onDecide={handleDecideHold}
            />
            <EvidenceCard
              analysis={linkedAnalysis}
              linkedTransfer={transfer}
              context="hold"
            />
          </div>
          <RecipientRestrictionCard
            recipient={transfer.recipient}
            restriction={activeRestriction}
            history={restrictionHistory}
            canCreate={false}
            createLockedHint={t("decision.lockedFromHold")}
            isMutating={revokeRestrictionMutation.isPending}
            onCreate={async () => false}
            onRevoke={handleRevokeRestriction}
          />
        </div>
      </div>
    </PageContainer>
  );
}
