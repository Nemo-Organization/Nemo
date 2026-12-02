"use client";

import { Fragment, useEffect } from "react";

import { QueryErrorState } from "@/components/shared/feedback/query-error-state";
import { Skeleton } from "@/components/ui/skeleton";
import { roleHomeRoute, ROUTES } from "@/config/routes";
import { useCurrentSession } from "@/hooks/use-session";
import { useRouter } from "@/i18n/navigation";
import type { SessionRole } from "@/lib/api/session";

// Guards routes by signed-in role; redirects unauthenticated users to /sign-in.
export function SessionGate({
  role = "CUSTOMER",
  children,
}: {
  role?: SessionRole;
  children: React.ReactNode;
}) {
  const session = useCurrentSession();
  const router = useRouter();
  const currentActor = session.data?.actor ?? null;

  useEffect(() => {
    if (session.isPending || session.isError) return;
    if (!currentActor) {
      router.replace(ROUTES.signIn);
      return;
    }
    if (currentActor.role !== role) {
      router.replace(roleHomeRoute(currentActor.role));
    }
  }, [currentActor, role, router, session.isError, session.isPending]);

  if (session.isError) {
    return (
      <QueryErrorState
        error={session.error}
        onRetry={() => void session.refetch()}
      />
    );
  }

  if (session.isPending || !currentActor || currentActor.role !== role) {
    return (
      <div className="space-y-4" aria-busy="true">
        <Skeleton className="h-8 w-64" />
        <Skeleton className="h-32 w-full" />
        <Skeleton className="h-64 w-full" />
      </div>
    );
  }

  const sessionKey = `${session.data?.sandbox_id ?? ""}:${currentActor.id}`;

  return <Fragment key={sessionKey}>{children}</Fragment>;
}
