import type { OpsDossierActivityToolDto } from "../types";

// Bounds shown to the operator before running an investigation.
export const INVESTIGATION_LIMITS = { seconds: 20, modelCalls: 5, toolCalls: 4 } as const;

export const OPS_INVESTIGATION_TOOLS: OpsDossierActivityToolDto[] = [
  "read_case",
  "search_related_reports",
  "lookup_reference",
  "get_batch_access_events",
];

// Default fallback restriction TTL when sandbox expiry metadata is unavailable.
export const DEFAULT_RESTRICTION_TTL_HOURS = 12;
