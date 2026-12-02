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
  primary:
    "border-emerald-600/35 bg-emerald-500/12 text-emerald-800 dark:border-emerald-400/40 dark:bg-emerald-500/15 dark:text-emerald-300",
  info: "border-brand-sky/75 bg-brand-sky/20 text-brand-navy dark:border-brand-sky/55 dark:bg-brand-sky/20 dark:text-brand-sky",
  warn: "border-amber-500/50 bg-amber-500/15 text-amber-800 dark:border-amber-400/45 dark:bg-amber-500/18 dark:text-amber-300",
  danger:
    "border-destructive/45 bg-destructive/12 text-destructive dark:border-destructive/50 dark:bg-destructive/18",
  muted: "border-border bg-muted text-muted-foreground",
};

export const TONE_BOX: Record<SemanticTone, string> = {
  primary:
    "border-emerald-600/30 bg-emerald-500/8 dark:border-emerald-400/30 dark:bg-emerald-500/10",
  info: "border-brand-sky/55 bg-brand-sky/12 dark:border-brand-sky/45 dark:bg-brand-sky/14",
  warn: "border-amber-500/45 bg-amber-500/10 dark:border-amber-400/35 dark:bg-amber-500/10",
  danger:
    "border-destructive/35 bg-destructive/8 dark:border-destructive/40 dark:bg-destructive/10",
  muted: "border-border bg-muted/60",
};

export const TONE_TEXT: Record<SemanticTone, string> = {
  primary: "text-emerald-700 dark:text-emerald-300",
  info: "text-blue-700 dark:text-brand-sky",
  warn: "text-amber-700 dark:text-amber-300",
  danger: "text-destructive",
  muted: "text-muted-foreground",
};

export const TONE_LEFT_BORDER: Record<SemanticTone, string> = {
  primary: "border-l-emerald-500",
  info: "border-l-brand-sky",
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
