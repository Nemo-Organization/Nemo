"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import {
  prepareSignInActors,
  readDemoMeta,
  SESSION_QUERY_KEY,
  SIGN_IN_ACTORS_QUERY_KEY,
  signInAsActor,
} from "@/lib/api/session";
import type { ActorDto, DemoScenarioDto } from "@/lib/api/types";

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
    onSuccess: async (me) => {
      for (const scope of ["transfer", "operator"]) {
        const queryKey = [scope];
        await queryClient.cancelQueries({ queryKey });
        queryClient.removeQueries({ queryKey });
      }
      queryClient.setQueryData(SESSION_QUERY_KEY, me);
      const freshActors = readDemoMeta()?.actors;
      if (freshActors) {
        queryClient.setQueryData(SIGN_IN_ACTORS_QUERY_KEY, freshActors);
      }
    },
  });
}
