import { AxiosError } from "axios";

import { apiClient, setCsrfToken } from "@/lib/api/client";
import type {
  ActorDto,
  BootstrapDto,
  DemoScenarioDto,
  MeDto,
} from "@/lib/api/types";

export type SessionRole = ActorDto["role"];

export const SESSION_QUERY_KEY = ["session", "me"] as const;
export const SIGN_IN_ACTORS_QUERY_KEY = ["auth", "actors"] as const;

const DEFAULT_SCENARIO: DemoScenarioDto = "MAIN_REFUND";
const META_STORAGE_KEY = "guardian.demo.meta";
const SIGNED_IN_STORAGE_KEY = "guardian.auth.signedIn";

type StoredDemoMeta = {
  sandbox_id: string;
  expires_at: string;
  actors: ActorDto[];
  controller_csrf_token: string;
};

function saveDemoMeta(meta: StoredDemoMeta) {
  try {
    sessionStorage.setItem(META_STORAGE_KEY, JSON.stringify(meta));
  } catch {
    // Ignore storage quota / SSR errors.
  }
}

function clearDemoMeta() {
  try {
    sessionStorage.removeItem(META_STORAGE_KEY);
  } catch {
    // Ignore SSR errors.
  }
}

export function readDemoMeta(): StoredDemoMeta | null {
  try {
    const raw = sessionStorage.getItem(META_STORAGE_KEY);
    return raw ? (JSON.parse(raw) as StoredDemoMeta) : null;
  } catch {
    return null;
  }
}

function isMetaFresh(meta: StoredDemoMeta | null): meta is StoredDemoMeta {
  if (!meta) return false;
  const expiryMs = Date.parse(meta.expires_at);
  return !Number.isNaN(expiryMs) && expiryMs > Date.now() + 60_000;
}

export function isSignedIn(): boolean {
  try {
    return sessionStorage.getItem(SIGNED_IN_STORAGE_KEY) === "1";
  } catch {
    return false;
  }
}

function markSignedIn() {
  try {
    sessionStorage.setItem(SIGNED_IN_STORAGE_KEY, "1");
  } catch {
    // Ignore SSR errors.
  }
}

export function signOutSession() {
  try {
    sessionStorage.removeItem(SIGNED_IN_STORAGE_KEY);
  } catch {
    // Ignore SSR errors.
  }
  setCsrfToken(null);
}

export async function getMe(): Promise<MeDto> {
  const { data } = await apiClient.get<MeDto>("/me");
  setCsrfToken(data.actor_csrf_token);
  return data;
}

export async function createDemo(
  scenario: DemoScenarioDto = DEFAULT_SCENARIO,
): Promise<BootstrapDto> {
  const { data } = await apiClient.post<BootstrapDto>("/demo/sessions", { scenario });
  setCsrfToken(data.actor_csrf_token);
  saveDemoMeta({
    sandbox_id: data.sandbox_id,
    expires_at: data.expires_at,
    actors: data.actors,
    controller_csrf_token: data.controller_csrf_token,
  });
  return data;
}

export async function selectActor(
  actorId: string,
  controllerCsrfToken: string,
): Promise<MeDto> {
  const { data } = await apiClient.post<MeDto>(
    "/demo/actors/select",
    { actor_id: actorId },
    { headers: { "X-CSRF-Token": controllerCsrfToken } },
  );
  setCsrfToken(data.actor_csrf_token);
  return data;
}

// Returns the active actor only if explicitly signed in and the backend cookie is valid.
export async function getCurrentSession(): Promise<MeDto | null> {
  if (!isSignedIn()) return null;

  try {
    return await getMe();
  } catch (error) {
    if (error instanceof AxiosError && error.response?.status === 401) {
      signOutSession();
      clearDemoMeta();
      return null;
    }
    throw error;
  }
}

// Loads selectable sandbox accounts, reusing the current sandbox when still valid.
export async function prepareSignInActors(): Promise<ActorDto[]> {
  const existing = readDemoMeta();
  if (isMetaFresh(existing)) return existing.actors;

  const boot = await createDemo(DEFAULT_SCENARIO);
  return boot.actors;
}

// Signs in as the chosen sandbox actor; transparently recreates sandbox if expired.
export async function signInAsActor(actor: ActorDto): Promise<MeDto> {
  const meta = readDemoMeta();

  if (isMetaFresh(meta)) {
    try {
      const me = await selectActor(actor.id, meta.controller_csrf_token);
      markSignedIn();
      return me;
    } catch (error) {
      const status = error instanceof AxiosError ? error.response?.status : undefined;
      if (status !== 401 && status !== 404) throw error;
    }
  }

  const boot = await createDemo(DEFAULT_SCENARIO);
  const matched =
    boot.actors.find(
      (item) => item.role === actor.role && item.display_name === actor.display_name,
    ) ?? boot.actors.find((item) => item.role === actor.role);

  if (!matched) {
    throw new Error("Matching sandbox actor not found");
  }

  const me = await selectActor(matched.id, boot.controller_csrf_token);
  markSignedIn();
  return me;
}
