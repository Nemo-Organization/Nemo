import type {
  AnalysisFindingDto,
  DossierActivityStatusDto,
  DossierFindingRelationDto,
  ReportStatusDto,
  RiskDecisionDto,
  TransferStatusDto,
} from "@/lib/api/types";

export type SemanticTone = "primary" | "info" | "warn" | "danger" | "muted";

export const TONE_BADGE: Record<SemanticTone, string> = {
  primary: "border-primary/40 bg-primary/10 text-primary",
  info: "border-sky-500/40 bg-sky-500/10 text-sky-700 dark:text-sky-400",
  warn: "border-amber-500/40 bg-amber-500/15 text-amber-700 dark:text-amber-400",
  danger: "border-destructive/40 bg-destructive/10 text-destructive",
  muted: "border-border bg-muted text-muted-foreground",
};

export const TONE_BOX: Record<SemanticTone, string> = {
  primary: "border-primary/25 bg-primary/5",
  info: "border-sky-500/30 bg-sky-500/5",
  warn: "border-amber-500/40 bg-amber-500/5",
  danger: "border-destructive/30 bg-destructive/5",
  muted: "border-border bg-muted/60",
};

export const TONE_TEXT: Record<SemanticTone, string> = {
  primary: "text-primary",
  info: "text-sky-700 dark:text-sky-400",
  warn: "text-amber-700 dark:text-amber-400",
  danger: "text-destructive",
  muted: "text-muted-foreground",
};

export const TONE_LEFT_BORDER: Record<SemanticTone, string> = {
  primary: "border-l-primary",
  info: "border-l-sky-500",
  warn: "border-l-amber-500",
  danger: "border-l-destructive",
  muted: "border-l-border",
};

export const DECISION_TONE: Record<RiskDecisionDto, SemanticTone> = {
  ALLOW: "primary",
  WARN: "warn",
  HOLD: "danger",
};

export const FINDING_TONE: Record<AnalysisFindingDto, SemanticTone> = {
  CONSISTENT: "primary",
  UNCERTAIN: "warn",
  MISMATCH: "danger",
};

export const TRANSFER_STATUS_TONE: Record<TransferStatusDto, SemanticTone> = {
  DRAFT: "muted",
  RISK_HELD: "warn",
  READY: "primary",
  SUCCEEDED: "primary",
  CANCELED: "muted",
  REJECTED: "danger",
  EXPIRED: "muted",
};

export const REPORT_STATUS_TONE: Record<ReportStatusDto, SemanticTone> = {
  RECEIVED: "info",
  IN_REVIEW: "warn",
  RESOLVED: "primary",
  DISMISSED: "muted",
};

export const RELATION_TONE: Record<DossierFindingRelationDto, SemanticTone> = {
  SUPPORTS_CONCERN: "danger",
  COUNTERS_CONCERN: "info",
  UNRESOLVED: "muted",
};

export const ACTIVITY_STATUS_TONE: Record<DossierActivityStatusDto, SemanticTone> = {
  SUCCEEDED: "primary",
  NOT_FOUND: "muted",
  DENIED: "danger",
  UNAVAILABLE: "warn",
};
