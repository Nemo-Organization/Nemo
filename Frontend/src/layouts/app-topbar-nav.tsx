"use client";

import type { Icon as PhosphorIcon } from "@phosphor-icons/react";
import { useTranslations } from "next-intl";
import {
  ArrowsLeftRightIcon,
  BellIcon,
  ClockCounterClockwiseIcon,
  FlagIcon,
  GavelIcon,
  ReceiptIcon,
  ShieldCheckIcon,
  SparkleIcon,
} from "@phosphor-icons/react/ssr";

import { ROUTES } from "@/config/routes";
import { setPageParam, usePageParam } from "@/hooks/use-tab-param";
import { Link, usePathname } from "@/i18n/navigation";
import type { SessionRole } from "@/lib/api/session";
import { cn } from "@/lib/utils";

type NavItem = {
  key: string;
  label: string;
  icon: PhosphorIcon;
  pathname: typeof ROUTES.transfer | typeof ROUTES.operator;
  param: "tab" | "queue";
  active: boolean;
};

const CUSTOMER_ITEMS = [
  { key: "transfer", icon: ArrowsLeftRightIcon },
  { key: "check", icon: SparkleIcon },
  { key: "refund", icon: ReceiptIcon },
  { key: "alerts", icon: BellIcon },
  { key: "history", icon: ClockCounterClockwiseIcon },
  { key: "reports", icon: FlagIcon },
] as const;

const OPERATOR_ITEMS = [
  { key: "reports", icon: FlagIcon },
  { key: "holds", icon: ShieldCheckIcon },
  { key: "restrictions", icon: GavelIcon },
  { key: "audit", icon: ClockCounterClockwiseIcon },
] as const;

function useRoleNavItems(role: SessionRole): NavItem[] {
  const tNav = useTranslations("common.navigation");
  const pathname = usePathname();
  const [tabParam] = usePageParam("tab");
  const [queueParam] = usePageParam("queue");

  if (role === "OPERATOR") {
    const onReportsDetail = pathname.startsWith(`${ROUTES.operator}/reports`);
    const onHoldsDetail = pathname.startsWith(`${ROUTES.operator}/holds`);
    const activeQueue = onReportsDetail
      ? "reports"
      : onHoldsDetail
        ? "holds"
        : pathname === ROUTES.operator
          ? OPERATOR_ITEMS.some((item) => item.key === queueParam)
            ? queueParam
            : "reports"
          : null;

    return OPERATOR_ITEMS.map(({ key, icon }) => ({
      key,
      label: tNav(`operatorQueues.${key}`),
      icon,
      pathname: ROUTES.operator,
      param: "queue",
      active: activeQueue === key,
    }));
  }

  const activeTab =
    pathname === ROUTES.transfer
      ? CUSTOMER_ITEMS.some((item) => item.key === tabParam)
        ? tabParam
        : "transfer"
      : null;

  return CUSTOMER_ITEMS.map(({ key, icon }) => ({
    key,
    label: tNav(`customerTabs.${key}`),
    icon,
    pathname: ROUTES.transfer,
    param: "tab",
    active: activeTab === key,
  }));
}

export function AppTopbarNav({
  role,
  variant,
}: {
  role: SessionRole;
  variant: "inline" | "subbar";
}) {
  const tNav = useTranslations("common.navigation");
  const pathname = usePathname();
  const items = useRoleNavItems(role);
  const isOperator = role === "OPERATOR";

  const handleClick = (
    event: React.MouseEvent<HTMLAnchorElement>,
    item: NavItem,
  ) => {
    if (
      event.metaKey ||
      event.ctrlKey ||
      event.shiftKey ||
      event.altKey ||
      event.button !== 0
    ) {
      return;
    }
    if (pathname === item.pathname) {
      event.preventDefault();
      setPageParam(item.param, item.key);
    }
  };

  if (variant === "inline") {
    return (
      <nav
        aria-label={tNav("main")}
        className={cn(
          "hidden items-center gap-0.5",
          isOperator ? "lg:flex" : "xl:flex",
        )}
      >
        {items.map((item) => {
          const Icon = item.icon;
          return (
            <Link
              key={item.key}
              href={{ pathname: item.pathname, query: { [item.param]: item.key } }}
              onClick={(event) => handleClick(event, item)}
              aria-current={item.active ? "page" : undefined}
              className={cn(
                "inline-flex h-8 shrink-0 items-center gap-1.5 border-b-2 border-transparent px-2.5 text-xs font-medium whitespace-nowrap transition-colors",
                item.active
                  ? "border-b-brand-yellow font-semibold text-foreground"
                  : "text-muted-foreground hover:text-foreground",
              )}
            >
              <Icon
                className="size-3.5 shrink-0"
                weight={item.active ? "fill" : "regular"}
                aria-hidden
              />
              <span>{item.label}</span>
            </Link>
          );
        })}
      </nav>
    );
  }

  return (
    <div
      className={cn(
        "border-t border-border/70 bg-muted/35",
        isOperator ? "lg:hidden" : "xl:hidden",
      )}
    >
      <nav
        aria-label={tNav("main")}
        className="mx-auto flex max-w-7xl flex-wrap items-center gap-1 px-4 py-1.5 sm:px-8"
      >
        {items.map((item) => {
          const Icon = item.icon;
          return (
            <Link
              key={item.key}
              href={{ pathname: item.pathname, query: { [item.param]: item.key } }}
              onClick={(event) => handleClick(event, item)}
              aria-current={item.active ? "page" : undefined}
              className={cn(
                "inline-flex min-h-9 min-w-fit flex-1 items-center justify-center gap-1.5 border-b-2 border-transparent px-2.5 py-1 text-xs font-medium whitespace-nowrap transition-colors",
                item.active
                  ? "border-b-brand-yellow font-semibold text-foreground"
                  : "text-muted-foreground hover:text-foreground",
              )}
            >
              <Icon
                className="size-3.5 shrink-0"
                weight={item.active ? "fill" : "regular"}
                aria-hidden
              />
              <span>{item.label}</span>
            </Link>
          );
        })}
      </nav>
    </div>
  );
}
