"use client";

import { useTranslations } from "next-intl";
import { CheckCircleIcon, LockSimpleIcon } from "@phosphor-icons/react/ssr";
import { AnimatePresence, m } from "motion/react";

import { StateBox } from "@/components/shared/feedback/state-box";
import { Button } from "@/components/ui/button";
import { fadeMotion } from "@/lib/ui/motion";

export type NoticeFooterState =
  | "published"
  | "dismissed"
  | "locked"
  | "confirming"
  | "ready";

export function NoticePublishFooter({
  state,
  count,
  isPublishing,
  onStartConfirm,
  onCancelConfirm,
  onConfirmPublish,
}: {
  state: NoticeFooterState;
  count: number;
  isPublishing: boolean;
  onStartConfirm: () => void;
  onCancelConfirm: () => void;
  onConfirmPublish: () => void;
}) {
  const t = useTranslations("operator.notice");

  return (
    <AnimatePresence mode="wait" initial={false}>
      <m.div key={state} {...fadeMotion}>
        {state === "published" && (
          <p className="flex items-center gap-2 border border-primary/25 bg-primary/5 p-3 text-sm font-medium">
            <CheckCircleIcon className="size-4 shrink-0 text-primary" aria-hidden />
            {t("published", { count })}
          </p>
        )}
        {state === "locked" && (
          <StateBox icon={LockSimpleIcon} title={t("locked.title")} hint={t("locked.hint")} />
        )}
        {state === "dismissed" && (
          <StateBox
            icon={LockSimpleIcon}
            title={t("dismissed.title")}
            hint={t("dismissed.hint")}
          />
        )}
        {state === "confirming" && (
          <div className="space-y-3 border border-primary/25 bg-primary/5 p-4">
            <p className="text-sm">{t("confirm", { count })}</p>
            <div className="flex gap-2">
              <Button variant="outline" disabled={isPublishing} onClick={onCancelConfirm}>
                {t("back")}
              </Button>
              <Button disabled={isPublishing} onClick={onConfirmPublish}>
                {isPublishing ? t("publishing") : t("confirmPublish")}
              </Button>
            </div>
          </div>
        )}
        {state === "ready" && (
          <Button disabled={count === 0} onClick={onStartConfirm}>
            {t("publish")}
          </Button>
        )}
      </m.div>
    </AnimatePresence>
  );
}
