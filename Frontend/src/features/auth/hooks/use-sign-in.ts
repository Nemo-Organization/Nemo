"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import {
  AUTH_MODE_QUERY_KEY,
  getAuthMode,
  prepareSignInActors,
  readDemoMeta,
  SESSION_QUERY_KEY,
  SIGN_IN_ACTORS_QUERY_KEY,
  signInWithCredentials,
  signInAsActor,
} from "@/lib/api/session";
import type { ActorDto, DemoScenarioDto } from "@/lib/api/types";

async function cancelIdentityQueries(queryClient: ReturnType<typeof useQueryClient>) {
  await Promise.all([
    queryClient.cancelQueries({ queryKey: ["transfer"] }),
    queryClient.cancelQueries({ queryKey: ["operator"] }),
  ]);
}

function clearIdentityQueries(queryClient: ReturnType<typeof useQueryClient>) {
  queryClient.removeQueries({ queryKey: ["transfer"] });
  queryClient.removeQueries({ queryKey: ["operator"] });
}

export function useAuthModeQuery() {
  return useQuery({
    queryKey: AUTH_MODE_QUERY_KEY,
    queryFn: getAuthMode,
    staleTime: Infinity,
    retry: 1,
  });
}

export function useSignInActorsQuery(enabled = true) {
  return useQuery({
    queryKey: SIGN_IN_ACTORS_QUERY_KEY,
    queryFn: prepareSignInActors,
    enabled,
    staleTime: 60_000,
  });
}

export function useSignInMutation() {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: ({ actor, scenario }: { actor: ActorDto; scenario: DemoScenarioDto }) =>
      signInAsActor(actor, scenario),
    onMutate: () => cancelIdentityQueries(queryClient),
    onSuccess: async (me) => {
      clearIdentityQueries(queryClient);
      queryClient.setQueryData(SESSION_QUERY_KEY, me);
      const freshActors = readDemoMeta()?.actors;
      if (freshActors) {
        queryClient.setQueryData(SIGN_IN_ACTORS_QUERY_KEY, freshActors);
      }
    },
  });
}

export function useJudgeSignInMutation() {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: ({ username, password }: { username: string; password: string }) =>
      signInWithCredentials(username, password),
    onMutate: () => cancelIdentityQueries(queryClient),
    onSuccess: (me) => {
      clearIdentityQueries(queryClient);
      queryClient.setQueryData(SESSION_QUERY_KEY, me);
    },
  });
}
