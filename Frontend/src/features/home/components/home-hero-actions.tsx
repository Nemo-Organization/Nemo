"use client";

import { useTranslations } from "next-intl";
import { ArrowRightIcon } from "@phosphor-icons/react/ssr";

import { buttonVariants } from "@/components/ui/button";
import { roleHomeRoute, ROUTES } from "@/config/routes";
import { useCurrentSession } from "@/hooks/use-session";
import { Link } from "@/i18n/navigation";
import { cn } from "@/lib/utils";

export function HomeHeroActions() {
  const t = useTranslations("home.hero");
  const session = useCurrentSession();
  const actor = session.data?.actor ?? null;

  const href = actor ? roleHomeRoute(actor.role) : ROUTES.signIn;
  const label = !actor
    ? t("signInCta")
    : actor.role === "OPERATOR"
      ? t("operatorCta")
      : t("cta");

  return (
    <div className="flex flex-wrap items-center gap-3 pt-1">
      <Link
        href={href}
        className={cn(buttonVariants({ variant: "brand", size: "lg" }), "group")}
      >
        {label}
        <ArrowRightIcon
          data-icon="inline-end"
          className="transition-transform group-hover:translate-x-1"
          aria-hidden
        />
      </Link>
    </div>
  );
}
