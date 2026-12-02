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
          <p className="flex items-center gap-2 border border-emerald-600/35 bg-emerald-500/10 p-3 text-sm font-medium dark:border-emerald-400/35 dark:bg-emerald-500/12">
            <CheckCircleIcon
              className="size-4 shrink-0 text-emerald-600 dark:text-emerald-400"
              aria-hidden
            />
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
          <div className="space-y-3 border border-brand-sky/55 bg-brand-sky/12 p-4">
            <p className="text-sm">{t("confirm", { count })}</p>
            <div className="flex flex-wrap gap-2">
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
          <Button disabled={count === 0} onClick={onStartConfirm} className="w-full sm:w-auto">
            {t("publish")}
          </Button>
        )}
      </m.div>
    </AnimatePresence>
  );
}
