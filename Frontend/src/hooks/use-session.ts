"use client";

import { useSyncExternalStore } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { ROUTES } from "@/config/routes";
import { useRouter } from "@/i18n/navigation";
import { advanceSessionIdentity } from "@/lib/api/client";
import {
  getCurrentSession,
  logoutCurrentSession,
  SESSION_QUERY_KEY,
} from "@/lib/api/session";
import type { MeDto } from "@/lib/api/types";

const subscribeToHydration = () => () => {};
const clientSnapshot = () => true;
const serverSnapshot = () => false;

export function useCurrentSession() {
  const hydrated = useSyncExternalStore(subscribeToHydration, clientSnapshot, serverSnapshot);
  const queryClient = useQueryClient();
  const query = useQuery({
    queryKey: SESSION_QUERY_KEY,
    queryFn: async () => {
      const previous = queryClient.getQueryData<MeDto | null>(SESSION_QUERY_KEY);
      const current = await getCurrentSession();
      const identityChanged =
        previous &&
        (!current ||
          previous.sandbox_id !== current.sandbox_id ||
          previous.actor.id !== current.actor.id);
      if (identityChanged) {
        advanceSessionIdentity();
        await Promise.all([
          queryClient.cancelQueries({ queryKey: ["transfer"] }),
          queryClient.cancelQueries({ queryKey: ["operator"] }),
        ]);
        queryClient.removeQueries({ queryKey: ["transfer"] });
        queryClient.removeQueries({ queryKey: ["operator"] });
      }
      return current;
    },
    staleTime: 0,
    refetchOnWindowFocus: true,
    enabled: hydrated,
  });
  // Keep cached session visible during background revalidation so window/tab
  // focus checks do not unmount pages or flash skeletons unless identity changes.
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

  return useMutation({
    mutationFn: logoutCurrentSession,
    onMutate: async () => {
      await Promise.all([
        queryClient.cancelQueries({ queryKey: ["transfer"] }),
        queryClient.cancelQueries({ queryKey: ["operator"] }),
      ]);
    },
    onSuccess: async () => {
      await Promise.all([
        queryClient.cancelQueries({ queryKey: ["transfer"] }),
        queryClient.cancelQueries({ queryKey: ["operator"] }),
      ]);
      queryClient.removeQueries({ queryKey: ["transfer"] });
      queryClient.removeQueries({ queryKey: ["operator"] });
      queryClient.setQueryData(SESSION_QUERY_KEY, null);
      router.replace(ROUTES.signIn);
    },
  });
}
