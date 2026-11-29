"use client";

import { useCallback } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";

import { ROUTES } from "@/config/routes";
import { useRouter } from "@/i18n/navigation";
import {
  getCurrentSession,
  SESSION_QUERY_KEY,
  signOutSession,
} from "@/lib/api/session";

export function useCurrentSession() {
  return useQuery({
    queryKey: SESSION_QUERY_KEY,
    queryFn: getCurrentSession,
    staleTime: 0,
  });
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
