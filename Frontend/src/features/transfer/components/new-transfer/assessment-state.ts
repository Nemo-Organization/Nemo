import type { TransferDto } from "../../types/transfer.types";

export function requiresAcknowledgement(transfer: TransferDto): boolean {
  return (transfer.status === "DRAFT" || transfer.status === "READY") &&
    transfer.assessment?.decision === "WARN";
}

// Object identity represents the precise version visible when the request began.
export function replaceIfCurrent(
  current: TransferDto | null,
  expected: TransferDto,
  replacement: TransferDto,
  sameSession: boolean,
): TransferDto | null {
  return sameSession && current === expected ? replacement : current;
}
