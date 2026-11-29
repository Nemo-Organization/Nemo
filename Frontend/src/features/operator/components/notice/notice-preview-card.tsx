"use client";

import { useState } from "react";
import { useTranslations } from "next-intl";
import { InfoIcon, MagnifyingGlassIcon } from "@phosphor-icons/react/ssr";
import { AnimatePresence, m } from "motion/react";

import { FormField } from "@/components/shared/forms/form-field";
import { StateBox } from "@/components/shared/feedback/state-box";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Skeleton } from "@/components/ui/skeleton";
import { Textarea } from "@/components/ui/textarea";
import { fadeMotion } from "@/lib/ui/motion";
import type { NoticePreviewDto, OpsReportStatusDto } from "../../types";
import { NoticeAudienceList } from "./notice-audience-list";
import { NoticePublishFooter, type NoticeFooterState } from "./notice-publish-footer";

type NoticeEdits = { title?: string; body?: string };
let currentDraft: { key: string; edits: NoticeEdits } | undefined;

// Audience from server-traced batch; publishing requires RESOLVED status.
export function NoticePreviewCard({
  preview,
  isLoading,
  hasBatch,
  investigated,
  status,
  isPublishing,
  onPublish,
}: {
  preview: NoticePreviewDto | null;
  isLoading: boolean;
  hasBatch: boolean;
  investigated: boolean;
  status: OpsReportStatusDto;
  isPublishing?: boolean;
  onPublish: (payload: {
    batch_id: string;
    title: string;
    body: string;
  }) => Promise<boolean>;
}) {
  const t = useTranslations("operator.notice");

  const stateKey = isLoading
    ? "loading"
    : preview
      ? "preview"
      : !hasBatch && !investigated
        ? "notInvestigated"
        : "noScope";

  return (
    <Card>
      <CardHeader>
        <CardTitle className="text-base font-semibold">{t("title")}</CardTitle>
        <CardDescription>{t("description")}</CardDescription>
      </CardHeader>
      <CardContent>
        <AnimatePresence mode="wait" initial={false}>
          {stateKey === "loading" && (
            <m.div key="loading" {...fadeMotion} className="space-y-3" aria-busy="true">
              <Skeleton className="h-24 w-full" />
              <Skeleton className="h-32 w-full" />
            </m.div>
          )}
          {stateKey === "notInvestigated" && (
            <m.div key="notInvestigated" {...fadeMotion}>
              <StateBox
                icon={MagnifyingGlassIcon}
                title={t("notInvestigated.title")}
                hint={t("notInvestigated.hint")}
              />
            </m.div>
          )}
          {stateKey === "noScope" && (
            <m.div key="noScope" {...fadeMotion}>
              <StateBox icon={InfoIcon} title={t("noScope.title")} hint={t("noScope.hint")} />
            </m.div>
          )}
          {stateKey === "preview" && preview && (
            <m.div key={`preview-${preview.batch_id}`} {...fadeMotion} className="space-y-4">
              <NoticeDraftEditor
                key={`${preview.source_report_id}-${preview.batch_id}`}
                preview={preview}
                status={status}
                isPublishing={Boolean(isPublishing)}
                onPublish={onPublish}
              />
            </m.div>
          )}
        </AnimatePresence>
      </CardContent>
    </Card>
  );
}

function NoticeDraftEditor({
  preview,
  status,
  isPublishing,
  onPublish,
}: {
  preview: NoticePreviewDto;
  status: OpsReportStatusDto;
  isPublishing: boolean;
  onPublish: (payload: {
    batch_id: string;
    title: string;
    body: string;
  }) => Promise<boolean>;
}) {
  const t = useTranslations("operator.notice");
  const draftKey = `${preview.source_report_id}-${preview.batch_id}`;
  const [edits, setEdits] = useState<NoticeEdits>(() =>
    currentDraft?.key === draftKey ? currentDraft.edits : {},
  );
  const title = edits.title ?? t("defaultTitle");
  const body = edits.body ?? t("defaultBody");
  const [fieldsMissing, setFieldsMissing] = useState(false);
  const [confirming, setConfirming] = useState(false);

  const footerState: NoticeFooterState = preview.already_published
    ? "published"
    : status === "DISMISSED"
      ? "dismissed"
      : status !== "RESOLVED"
        ? "locked"
        : confirming
          ? "confirming"
          : "ready";

  const canEdit = footerState === "ready" || footerState === "confirming";

  function editField(field: keyof NoticeEdits, value: string) {
    const next = { ...edits, [field]: value };
    currentDraft = { key: draftKey, edits: next };
    setEdits(next);
    setFieldsMissing(false);
  }

  const handleStartConfirm = () => {
    if (!title.trim() || !body.trim()) {
      setFieldsMissing(true);
      return;
    }
    setFieldsMissing(false);
    setConfirming(true);
  };

  const handleConfirmPublish = async () => {
    const ok = await onPublish({
      batch_id: preview.batch_id,
      title: title.trim(),
      body: body.trim(),
    });
    if (ok) {
      if (currentDraft?.key === draftKey) currentDraft = undefined;
      setConfirming(false);
    }
  };

  return (
    <>
      {!preview.already_published && <div className="space-y-3 border bg-secondary/45 p-4">
        <p className="text-xs font-medium text-muted-foreground">{t("template")}</p>
        {canEdit ? (
          <>
            <FormField htmlFor="notice-title" label={t("titleLabel")}>
              <Input
                id="notice-title"
                maxLength={120}
                value={title}
                disabled={isPublishing}
                onChange={(e) => editField("title", e.target.value)}
              />
            </FormField>
            <FormField
              htmlFor="notice-body"
              label={t("bodyLabel")}
              error={fieldsMissing ? t("fieldsRequired") : undefined}
            >
              <Textarea
                id="notice-body"
                rows={3}
                maxLength={1000}
                value={body}
                disabled={isPublishing}
                onChange={(e) => editField("body", e.target.value)}
                className="bg-card p-2.5 text-sm md:text-sm"
              />
            </FormField>
          </>
        ) : (
          <div className="space-y-1">
            <p className="text-sm font-medium">{title || "-"}</p>
            <p className="text-sm">{body || "-"}</p>
          </div>
        )}
      </div>}

      <NoticeAudienceList preview={preview} />

      <NoticePublishFooter
        state={footerState}
        count={preview.count}
        isPublishing={isPublishing}
        onStartConfirm={handleStartConfirm}
        onCancelConfirm={() => setConfirming(false)}
        onConfirmPublish={() => void handleConfirmPublish()}
      />
    </>
  );
}
