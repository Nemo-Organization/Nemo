import { readDemoMeta } from "@/lib/api/session";
import { DEFAULT_RESTRICTION_TTL_HOURS } from "../constants/operator.constants";

// Caps restriction expiry inside sandbox lifetime per OpenAPI contract.
export function computeRestrictionExpiry(): string {
  const now = Date.now();
  const desired = now + DEFAULT_RESTRICTION_TTL_HOURS * 60 * 60 * 1000;
  const sandboxExpiry = readDemoMeta()?.expires_at;
  if (sandboxExpiry) {
    const sandboxMs = Date.parse(sandboxExpiry);
    if (!Number.isNaN(sandboxMs) && sandboxMs > now + 60_000) {
      return new Date(Math.min(desired, sandboxMs - 60_000)).toISOString();
    }
  }
  return new Date(desired).toISOString();
}
