export function formatVnd(
  value: number,
  locale: string,
  signDisplay?: Intl.NumberFormatOptions["signDisplay"],
) {
  return new Intl.NumberFormat(locale, {
    style: "currency",
    currency: "VND",
    signDisplay,
  }).format(value);
}

// Short readable prefix for UUID identifiers.
export function shortId(id: string) {
  return id.slice(0, 8);
}

// "7c1e4b2a-...-5b0f2c3da90b" -> "TRF 7c1e...a90b"
export function formatTransferRef(transferId: string) {
  return `TRF ${transferId.slice(0, 4)}...${transferId.slice(-4)}`;
}

// Assessment snapshots can contain exact half-VND values.
export function formatBaselineVnd(value: number, locale: string) {
  return new Intl.NumberFormat(locale, {
    style: "currency",
    currency: "VND",
    maximumFractionDigits: 1,
  }).format(value);
}
