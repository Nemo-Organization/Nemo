"use client";

import Image from "next/image";
import { useLocale, useTranslations } from "next-intl";
import {
  ShieldCheckIcon,
  SignInIcon,
  SignOutIcon,
  UserIcon,
} from "@phosphor-icons/react/ssr";

import { ThemeToggle } from "@/components/shared/theme/theme-toggle";
import { Button, buttonVariants } from "@/components/ui/button";
import { ROUTES } from "@/config/routes";
import { useCurrentSession, useSignOut } from "@/hooks/use-session";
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

  const actor = session.data?.actor ?? null;
  const navItem = actor ? ROLE_NAV[actor.role] : null;
  const isActive = (href: string) =>
    pathname === href || pathname.startsWith(`${href}/`);
  const onSignInPage = pathname === ROUTES.signIn;

  return (
    <header className="border-b bg-card">
      <div className="mx-auto flex h-14 max-w-7xl items-center justify-between gap-4 px-6 sm:px-8">
        <div className="flex items-center gap-6">
          <Link
            href={ROUTES.home}
            aria-label={t("home")}
            className="flex items-center gap-2 transition-opacity hover:opacity-80"
          >
            <Image
              src="/icon.png"
              alt=""
              width={24}
              height={24}
              className="size-6 object-contain dark:invert"
            />
            <span className="text-sm font-semibold tracking-tight text-foreground">
              Nemo
            </span>
          </Link>

          {navItem && (
            <nav
              aria-label={t("main")}
              className="flex items-center gap-1 overflow-x-auto"
            >
              <Link
                href={navItem.href}
                aria-current={isActive(navItem.href) ? "page" : undefined}
                className={cn(
                  "px-3 py-1.5 text-xs font-medium transition-colors",
                  isActive(navItem.href)
                    ? "bg-secondary text-primary"
                    : "text-muted-foreground hover:bg-accent/50 hover:text-foreground",
                )}
              >
                {t(navItem.key)}
              </Link>
            </nav>
          )}
        </div>

        <div className="flex items-center gap-2">
          {actor ? (
            <div className="flex items-center gap-2">
              <div className="hidden items-center gap-1.5 border border-border bg-secondary/40 px-2.5 py-1 text-xs sm:inline-flex">
                {actor.role === "OPERATOR" ? (
                  <ShieldCheckIcon className="size-3.5 text-primary" aria-hidden />
                ) : (
                  <UserIcon className="size-3.5 text-primary" aria-hidden />
                )}
                <span className="font-medium text-foreground">
                  {actor.display_name}
                </span>
                <span className="text-muted-foreground">
                  ({t(`roles.${actor.role}`)})
                </span>
              </div>
              <Button
                type="button"
                variant="outline"
                size="sm"
                onClick={signOut}
                className="h-8 gap-1.5 px-2.5 text-xs"
              >
                <SignOutIcon className="size-3.5" aria-hidden />
                <span>{t("signOut")}</span>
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
            className="flex items-center border border-border bg-background"
            role="group"
            aria-label={t("language")}
          >
            {routing.locales.map((targetLocale) => {
              const selected = locale === targetLocale;
              return (
                <button
                  key={targetLocale}
                  type="button"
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
