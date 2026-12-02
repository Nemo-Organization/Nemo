"use client";

import { useTranslations } from "next-intl";

// The API carries both prose and fixed server messages as strings. Only map exact server copy.
const SERVER_TEXT: ReadonlyMap<string, string> = new Map([
  ["Access records corroborate legitimate reads; they never prove fault or guilt.", "accessCaveat"],
  ["A forwarded or copied screenshot can contain an issued code; it cannot prove who leaked it.", "forwardedCaveat"],
  ["Linked screenshot transcription is model-derived; inspect the original image.", "linkedTranscription"],
  ["Screenshot transcription is model-derived; inspect the original image.", "modelTranscription"],
  ["Screenshot transcription is OCR-extracted; inspect the original image.", "ocrTranscription"],
  ["Analysis timed out before completion; official facts remain valid.", "analysisTimeout"],
  ["Analysis could not complete; official facts remain valid.", "analysisFailed"],
  ["Investigation timed out before completion; review original evidence and exact trace.", "investigationTimeout"],
  ["Investigation could not complete; review original evidence and exact trace.", "investigationFailed"],
  ["Candidate linked for review using the quoted report excerpt; the relationship and source of disclosure remain unverified.", "relatedCaveat"],
  ["Recorded system facts establish only an investigation scope. Access may be legitimate, and a copied or forwarded reference does not prove who disclosed information or establish fault.", "traceFinding"],
  ["Possible OTP/secret request detected in quoted evidence; never share OTP, PIN, or verification codes with anyone.", "otpCheck"],
  ["Tool arguments or source scope were denied.", "toolDenied"],
  ["Tool result was unavailable within the run bounds.", "toolUnavailable"],
  ["No matching permitted records were found.", "toolNotFound"],
  ["Retrieved scoped evidence for operator review.", "toolSucceeded"],
]);

export function isSystemEvidenceText(text: string): boolean {
  return SERVER_TEXT.has(text);
}

export function partitionEvidenceText(items: readonly string[]): {
  aiItems: string[];
  systemItems: string[];
} {
  const aiItems: string[] = [];
  const systemItems: string[] = [];
  for (const item of items) {
    if (SERVER_TEXT.has(item)) {
      systemItems.push(item);
    } else {
      aiItems.push(item);
    }
  }
  return { aiItems, systemItems };
}

export function useEvidenceText() {
  const t = useTranslations("common.evidenceText");
  return (text: string) => {
    const key = SERVER_TEXT.get(text);
    return key ? t(key) : text;
  };
}
