"use client";

import { useTranslations } from "next-intl";
import { CircleNotchIcon, SparkleIcon } from "@phosphor-icons/react/ssr";
import { AnimatePresence, m } from "motion/react";

import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { cardVariants, fadeMotion } from "@/lib/ui/motion";
import {
  INVESTIGATION_LIMITS,
  OPS_INVESTIGATION_TOOLS,
} from "../../constants/operator.constants";
import type { InvestigationDto, TraceDto } from "../../types";
import { InvestigationFindings } from "./investigation-findings";

export function InvestigationCard({
  run,
  trace,
  running,
  onRun,
}: {
  run: InvestigationDto | null;
  trace: TraceDto;
  running: boolean;
  onRun: () => void;
}) {
  const t = useTranslations("operator.investigation");

  return (
    <Card>
      <CardHeader>
        <CardTitle className="text-base font-semibold">{t("title")}</CardTitle>
        <CardDescription>{t("description")}</CardDescription>
      </CardHeader>
      <CardContent className="space-y-4">
        <AnimatePresence mode="wait" initial={false}>
          {running ? (
            <m.div key="running" {...fadeMotion} className="space-y-3" aria-live="polite">
              <div className="flex items-center gap-2 border bg-secondary/40 p-3 text-sm text-muted-foreground">
                <CircleNotchIcon className="size-4 shrink-0 animate-spin" aria-hidden />
                {t("runningHint")}
              </div>
              <Skeleton className="h-16" />
              <Skeleton className="h-24" />
            </m.div>
          ) : run ? (
            <m.div
              key={run.run_id}
              variants={cardVariants}
              initial="hidden"
              animate="visible"
              exit="exit"
              className="space-y-5"
            >
              <InvestigationFindings run={run} trace={trace} />
            </m.div>
          ) : (
            <m.div
              key="idle"
              {...fadeMotion}
              className="space-y-1.5 border bg-secondary/40 p-3 text-xs text-muted-foreground"
            >
              <p>
                {t("allowedTools")}{" "}
                <span className="font-medium text-foreground">
                  {OPS_INVESTIGATION_TOOLS.map((tool) => t(`tool.${tool}`)).join(", ")}
                </span>
              </p>
              <p>
                {t("limits", {
                  seconds: INVESTIGATION_LIMITS.seconds,
                  models: INVESTIGATION_LIMITS.modelCalls,
                  tools: INVESTIGATION_LIMITS.toolCalls,
                })}
              </p>
            </m.div>
          )}
        </AnimatePresence>

        <div className="flex flex-wrap items-center gap-3 border-t pt-4">
          <Button
            variant={run ? "outline" : "brand"}
            disabled={running}
            onClick={onRun}
            className="w-full sm:w-auto"
          >
            {running ? (
              <CircleNotchIcon data-icon="inline-start" className="animate-spin" aria-hidden />
            ) : (
              !run && <SparkleIcon data-icon="inline-start" weight="fill" aria-hidden />
            )}
            {running ? t("running") : run ? t("rerun") : t("run")}
          </Button>
          {run && !running && (
            <p className="text-xs text-muted-foreground">{t("rerunHint")}</p>
          )}
        </div>
      </CardContent>
    </Card>
  );
}
