"use client";

import { useTranslations } from "next-intl";
import {
  GavelIcon,
  MagnifyingGlassIcon,
  MegaphoneIcon,
} from "@phosphor-icons/react/ssr";

import { PageContainer } from "@/components/layout/page-container";
import { PageHeader } from "@/components/layout/page-header";
import { PageTabsList } from "@/components/layout/page-tabs";
import { TabPanelMotion } from "@/components/motion/tab-panel-motion";
import { BackLink } from "@/components/layout/back-link";
import { QueryErrorState } from "@/components/shared/feedback/query-error-state";
import { SessionGate } from "@/components/shared/providers/session-gate";
import { Tabs, TabsContent } from "@/components/ui/tabs";
import { ROUTES } from "@/config/routes";
import { useTabParam } from "@/hooks/use-tab-param";
import { shortId } from "@/lib/format";
import {
  useOpsNoticePreviewQuery,
  useOpsReportQuery,
} from "../../hooks/use-operator-queries";
import { useReportDetailActions } from "../../hooks/use-report-detail-actions";
import type { OpsRecipientDto } from "../../types";
import { InvestigationCard } from "../investigation/investigation-card";
import { NoticePreviewCard } from "../notice/notice-preview-card";
import { RecipientRestrictionCard } from "../restriction/recipient-restriction-card";
import { DetailSkeleton } from "../shared/detail-skeleton";
import { EvidenceCard } from "../shared/evidence-card";
import { ReportReviewActions } from "./report-review-actions";
import { ReportSummaryCard } from "./report-summary-card";

const TABS = ["investigate", "decision", "notice"] as const;
type DetailTab = (typeof TABS)[number];

const TAB_ICONS = {
  investigate: MagnifyingGlassIcon,
  decision: GavelIcon,
  notice: MegaphoneIcon,
} satisfies Record<DetailTab, unknown>;

export function ReportDetailView({
  reportId,
  initialTab,
}: {
  reportId: string;
  initialTab?: string;
}) {
  return (
    <SessionGate role="OPERATOR">
      <ReportDetailContent reportId={reportId} initialTab={initialTab} />
    </SessionGate>
  );
}

function ReportDetailContent({
  reportId,
  initialTab,
}: {
  reportId: string;
  initialTab?: string;
}) {
  const t = useTranslations("operator");
  const { active, setActive, direction } = useTabParam(TABS, {
    fallback: "investigate",
    serverValue: initialTab,
  });

  const detailQuery = useOpsReportQuery(reportId);
  const recipientId = detailQuery.data?.report.recipient_account_id ?? "";
  const actions = useReportDetailActions(reportId, recipientId);

  const tracedBatchId = detailQuery.data?.trace.references[0]?.batch_id ?? null;
  const noticePreviewQuery = useOpsNoticePreviewQuery(
    detailQuery.data && active === "notice" ? reportId : null,
    active === "notice" ? tracedBatchId : null,
  );

  if (detailQuery.isPending) return <DetailSkeleton />;

  if (detailQuery.isError) {
    return (
      <PageContainer className="space-y-6">
        <BackLink href={{ pathname: ROUTES.operator, query: { queue: "reports" } }}>
          {t("back")}
        </BackLink>
        <QueryErrorState
          error={detailQuery.error}
          onRetry={() => void detailQuery.refetch()}
        />
      </PageContainer>
    );
  }

  const detail = detailQuery.data;
  const { report, analysis, trace } = detail;
  const recipient: OpsRecipientDto = detail.recipient ??
    report.recipient ?? {
      id: report.recipient_account_id,
      display_name: shortId(report.recipient_account_id),
      bank_code: "-",
      masked_identifier: "-",
    };
  const reporter = detail.reporter ?? report.reporter ?? null;
  const activeRun = actions.latestRun ?? detail.latest_investigation ?? null;

  return (
    <PageContainer className="space-y-6">
      <BackLink href={{ pathname: ROUTES.operator, query: { queue: "reports" } }}>
        {t("back")}
      </BackLink>

      <div className="flex flex-col gap-4 lg:flex-row lg:items-start lg:justify-between">
        <PageHeader
          title={t("reports.detailTitle", { id: shortId(report.id) })}
          description={report.narrative}
        />
        <ReportReviewActions
          status={report.status}
          isPending={actions.isReviewing}
          onReview={actions.reviewReport}
        />
      </div>

      <ReportSummaryCard
        recipient={recipient}
        reporter={reporter}
        status={report.status}
        createdAt={report.created_at}
      />

      <Tabs
        value={active}
        onValueChange={(value) => setActive(value as DetailTab)}
        className="space-y-5"
      >
        <PageTabsList
          label={t("reports.tabs.label")}
          active={active}
          items={TABS.map((value) => ({
            value,
            label: t(`reports.tabs.${value}`),
            icon: TAB_ICONS[value],
          }))}
        />

        <TabsContent value="investigate" className="mt-0">
          <TabPanelMotion direction={direction}>
            <div className="grid grid-cols-1 items-start gap-6 lg:grid-cols-2">
              <div className="lg:sticky lg:top-20">
                <EvidenceCard
                  analysis={analysis}
                  linkedTransfer={detail.linked_transfer}
                  linkedOrderReference={detail.linked_order_reference}
                  context="report"
                  stickyScroll
                />
              </div>
              <InvestigationCard
                run={activeRun}
                trace={trace}
                running={actions.isInvestigating}
                onRun={() => void actions.runInvestigation()}
              />
            </div>
          </TabPanelMotion>
        </TabsContent>

        <TabsContent value="decision" className="mt-0">
          <TabPanelMotion direction={direction}>
            <RecipientRestrictionCard
              recipient={recipient}
              restriction={detail.active_restriction ?? null}
              history={detail.restriction_history ?? []}
              canCreate={report.status === "RESOLVED"}
              createLockedHint={t("decision.lockedNeedResolved")}
              isMutating={actions.isRestrictionBusy}
              onCreate={actions.createRestriction}
              onRevoke={actions.revokeRestriction}
            />
          </TabPanelMotion>
        </TabsContent>

        <TabsContent value="notice" className="mt-0">
          <TabPanelMotion direction={direction}>
            <NoticePreviewCard
              preview={noticePreviewQuery.data ?? null}
              isLoading={Boolean(tracedBatchId) && noticePreviewQuery.isPending}
              hasBatch={Boolean(tracedBatchId)}
              investigated={activeRun !== null}
              status={report.status}
              isPublishing={actions.isPublishingNotice}
              onPublish={actions.publishNotice}
            />
          </TabPanelMotion>
        </TabsContent>
      </Tabs>
    </PageContainer>
  );
}
