"use client";

import Image from "next/image";
import { useLocale, useTranslations } from "next-intl";
import {
  ArrowsLeftRightIcon,
  ShieldCheckIcon,
  SignInIcon,
  SignOutIcon,
  UserIcon,
} from "@phosphor-icons/react/ssr";

import { ThemeToggle } from "@/components/shared/theme/theme-toggle";
import { Button, buttonVariants } from "@/components/ui/button";
import { ROUTES } from "@/config/routes";
import { useCurrentSession, useSignOut } from "@/hooks/use-session";
import { useApiErrorToast } from "@/hooks/use-api-error-toast";
import { Link, usePathname, useRouter } from "@/i18n/navigation";
import { routing } from "@/i18n/routing";
import type { SessionRole } from "@/lib/api/session";
import { cn } from "@/lib/utils";

const ROLE_NAV: Record<SessionRole, { key: "transfer" | "operator"; href: string }> = {
  CUSTOMER: { key: "transfer", href: ROUTES.transfer },
  OPERATOR: { key: "operator", href: ROUTES.operator },
};

export function AppTopbar() {
  const t = useTranslations("common.navigation");
  const pathname = usePathname();
  const locale = useLocale();
  const router = useRouter();
  const session = useCurrentSession();
  const signOut = useSignOut();
  const notifyError = useApiErrorToast();

  const actor = session.data?.actor ?? null;
  const navItem = actor ? ROLE_NAV[actor.role] : null;
  const isActive = (href: string) =>
    pathname === href || pathname.startsWith(`${href}/`);
  const onSignInPage = pathname === ROUTES.signIn;

  return (
    <header className="border-b bg-card">
      <div className="mx-auto flex h-14 max-w-7xl items-center justify-between gap-2 px-3 sm:gap-4 sm:px-8">
        <div className="flex shrink-0 items-center gap-2 sm:gap-6">
          <Link
            href={ROUTES.home}
            aria-label={t("home")}
            className="flex shrink-0 items-center gap-2 transition-opacity hover:opacity-80"
          >
            <Image
              src="/icon.png"
              alt=""
              width={24}
              height={24}
              className="size-6 object-contain dark:invert"
            />
            <span className="hidden text-sm font-semibold tracking-tight text-foreground min-[375px]:inline">
              Nemo
            </span>
          </Link>

          {navItem && (
            <nav
              aria-label={t("main")}
              className="flex shrink-0 items-center"
            >
              <Link
                href={navItem.href}
                aria-current={isActive(navItem.href) ? "page" : undefined}
                className={cn(
                  "inline-flex min-h-8 items-center whitespace-nowrap px-2 py-1.5 text-xs font-medium transition-colors sm:px-3",
                  isActive(navItem.href)
                    ? "bg-secondary text-primary"
                    : "text-muted-foreground hover:bg-accent/50 hover:text-foreground",
                )}
              >
                {navItem.key === "operator" ? (
                  <ShieldCheckIcon className="size-4 sm:hidden" aria-hidden />
                ) : (
                  <ArrowsLeftRightIcon className="size-4 sm:hidden" aria-hidden />
                )}
                <span className="sr-only sm:not-sr-only">{t(navItem.key)}</span>
              </Link>
            </nav>
          )}
        </div>

        <div className="flex min-w-0 items-center gap-1.5 sm:gap-2">
          {actor ? (
            <div className="flex min-w-0 items-center gap-2">
              <div className="hidden min-w-0 items-center gap-1.5 border border-border bg-secondary/40 px-2.5 py-1 text-xs sm:inline-flex">
                {actor.role === "OPERATOR" ? (
                  <ShieldCheckIcon className="size-3.5 shrink-0 text-primary" aria-hidden />
                ) : (
                  <UserIcon className="size-3.5 shrink-0 text-primary" aria-hidden />
                )}
                <span className="min-w-0 truncate font-medium text-foreground" title={actor.display_name}>
                  {actor.display_name}
                </span>
                <span className="shrink-0 whitespace-nowrap text-muted-foreground">
                  ({t(`roles.${actor.role}`)})
                </span>
              </div>
              <Button
                type="button"
                variant="outline"
                size="sm"
                onClick={() => void signOut.mutateAsync().catch(notifyError)}
                disabled={signOut.isPending}
                className="h-8 gap-1.5 px-2.5 text-xs"
              >
                <SignOutIcon className="size-3.5" aria-hidden />
                <span className="sr-only min-[375px]:not-sr-only">{t("signOut")}</span>
              </Button>
            </div>
          ) : (
            !session.isPending &&
            !onSignInPage && (
              <Link
                href={ROUTES.signIn}
                className={cn(buttonVariants({ size: "sm" }), "h-8 gap-1.5 px-3 text-xs")}
              >
                <SignInIcon className="size-3.5" aria-hidden />
                <span>{t("signIn")}</span>
              </Link>
            )
          )}

          <ThemeToggle />

          <div
            className="flex shrink-0 items-center border border-border bg-background"
            role="group"
            aria-label={t("language")}
          >
            {routing.locales.map((targetLocale) => {
              const selected = locale === targetLocale;
              return (
                <button
                  key={targetLocale}
                  type="button"
                  aria-pressed={selected}
                  onClick={() => {
                    if (selected) return;
                    const query = Object.fromEntries(new URLSearchParams(window.location.search));
                    router.replace({ pathname, query }, { locale: targetLocale });
                  }}
                  className={cn(
                    "px-2 py-1 text-xs font-medium uppercase transition-colors",
                    selected
                      ? "bg-primary text-primary-foreground"
                      : "text-muted-foreground hover:text-foreground",
                  )}
                >
                  {targetLocale}
                </button>
              );
            })}
          </div>
        </div>
      </div>
    </header>
  );
}
