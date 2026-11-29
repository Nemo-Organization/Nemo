"use client";

import { useCallback, useSyncExternalStore } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";

import { ROUTES } from "@/config/routes";
import { useRouter } from "@/i18n/navigation";
import {
  getCurrentSession,
  SESSION_QUERY_KEY,
  signOutSession,
} from "@/lib/api/session";

const subscribeToHydration = () => () => {};
const clientSnapshot = () => true;
const serverSnapshot = () => false;

export function useCurrentSession() {
  const hydrated = useSyncExternalStore(subscribeToHydration, clientSnapshot, serverSnapshot);
  const query = useQuery({
    queryKey: SESSION_QUERY_KEY,
    queryFn: getCurrentSession,
    staleTime: 0,
    enabled: hydrated,
  });
  // A sibling may populate the cache before this subtree finishes hydrating.
  return {
    data: hydrated ? query.data : undefined,
    isPending: !hydrated || query.isPending,
    isError: hydrated && query.isError,
    error: query.error,
    refetch: query.refetch,
  };
}

export function useSignOut() {
  const queryClient = useQueryClient();
  const router = useRouter();

  return useCallback(() => {
    signOutSession();
    queryClient.setQueryData(SESSION_QUERY_KEY, null);
    void queryClient.invalidateQueries({ queryKey: ["transfer"] });
    void queryClient.invalidateQueries({ queryKey: ["operator"] });
    router.replace(ROUTES.signIn);
  }, [queryClient, router]);
}
