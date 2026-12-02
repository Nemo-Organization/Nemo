import { useTranslations } from "next-intl";
import {
  ArrowsLeftRightIcon,
  ReceiptIcon,
  ShieldCheckIcon,
  SparkleIcon,
} from "@phosphor-icons/react/ssr";

import { PageContainer } from "@/components/layout/page-container";
import { cn } from "@/lib/utils";
import { HomeHeroActions } from "./home-hero-actions";

// Regular weight on transfer arrows avoids stray duotone fill.
const FEATURES = [
  { key: "transfer", icon: ArrowsLeftRightIcon, weight: "regular", iconClass: "text-brand-sky" },
  { key: "risk", icon: ShieldCheckIcon, weight: "duotone", iconClass: "text-primary" },
  { key: "check", icon: SparkleIcon, weight: "duotone", iconClass: "text-blue-600 dark:text-brand-sky" },
  { key: "refund", icon: ReceiptIcon, weight: "duotone", iconClass: "text-amber-500 dark:text-brand-yellow" },
] as const;

export function HomeView() {
  const t = useTranslations("home");
  const app = useTranslations("common.app");

  return (
    <PageContainer className="space-y-8">
      <section className="relative overflow-hidden border border-t-4 border-t-brand-yellow bg-card px-5 py-8 shadow-2xs sm:px-12 sm:py-16">
        <div
          aria-hidden
          className="pointer-events-none absolute -top-24 -right-24 size-80 rounded-full bg-brand-sky/25 blur-3xl dark:bg-brand-sky/18"
        />
        <div
          aria-hidden
          className="pointer-events-none absolute -bottom-28 -left-16 size-72 rounded-full bg-brand-yellow/35 blur-3xl dark:bg-brand-yellow/15"
        />

        <div className="relative max-w-2xl space-y-4 sm:space-y-5">
          <p className="inline-flex items-center gap-2 border border-brand-sky/50 bg-secondary px-3 py-1 text-xs font-medium text-primary">
            <ShieldCheckIcon className="size-3.5 shrink-0 text-brand-sky" weight="duotone" aria-hidden />
            {t("hero.eyebrow")}
          </p>
          <h1 className="text-2xl font-semibold tracking-tight text-foreground sm:text-4xl">
            {app("name")}
          </h1>
          <p className="text-base font-medium text-foreground sm:text-lg">{t("hero.title")}</p>
          <p className="text-sm leading-relaxed text-muted-foreground sm:text-base">
            {t("hero.description")}
          </p>
          <HomeHeroActions />
        </div>
      </section>

      <section className="space-y-4">
        <h2 className="text-lg font-semibold tracking-tight text-foreground">
          {t("features.title")}
        </h2>
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
          {FEATURES.map(({ key, icon: Icon, weight, iconClass }) => (
            <div
              key={key}
              className="space-y-3 border bg-card p-5 shadow-2xs transition-colors hover:border-brand-sky hover:bg-accent/45"
            >
              <Icon className={cn("size-7", iconClass)} weight={weight} aria-hidden />
              <h3 className="font-semibold text-foreground">
                {t(`features.items.${key}.title`)}
              </h3>
              <p className="text-xs leading-relaxed text-muted-foreground">
                {t(`features.items.${key}.description`)}
              </p>
            </div>
          ))}
        </div>
      </section>
    </PageContainer>
  );
}
