import type * as React from "react";
import { ArrowLeftIcon } from "@phosphor-icons/react/ssr";

import { buttonVariants } from "@/components/ui/button";
import { Link } from "@/i18n/navigation";
import { cn } from "@/lib/utils";

// Ghost navigation link with leading back arrow.
export function BackLink({
  href,
  children,
}: {
  href: React.ComponentProps<typeof Link>["href"];
  children: React.ReactNode;
}) {
  return (
    <Link
      href={href}
      className={cn(buttonVariants({ variant: "ghost", size: "sm" }), "-ml-3")}
    >
      <ArrowLeftIcon data-icon="inline-start" aria-hidden />
      {children}
    </Link>
  );
}
