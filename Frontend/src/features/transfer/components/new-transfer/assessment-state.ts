import type { TransferDto } from "../../types/transfer.types";

export function requiresAcknowledgement(transfer: TransferDto): boolean {
  return (transfer.status === "DRAFT" || transfer.status === "READY") &&
    transfer.assessment?.decision === "WARN";
}
