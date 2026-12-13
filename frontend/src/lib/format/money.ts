const DECIMAL_PATTERN = /^(\d+)(?:\.(\d{1,2}))?$/;

export function toPaise(value: string): bigint | null {
  const match = DECIMAL_PATTERN.exec(value.trim());
  if (!match) return null;
  return BigInt(match[1]) * 100n + BigInt((match[2] ?? "").padEnd(2, "0"));
}

export function multiplyPaise(value: string, quantity: number): bigint | null {
  const paise = toPaise(value);
  if (paise === null || !Number.isSafeInteger(quantity) || quantity < 0)
    return null;
  return paise * BigInt(quantity);
}

function groupIndianDigits(value: string): string {
  if (value.length <= 3) return value;
  const lastThree = value.slice(-3);
  const remaining = value.slice(0, -3).replace(/\B(?=(\d{2})+(?!\d))/g, ",");
  return `${remaining},${lastThree}`;
}

export function formatPaise(paise: bigint): string {
  const sign = paise < 0n ? "−" : "";
  const absolute = paise < 0n ? -paise : paise;
  const rupees = (absolute / 100n).toString();
  const cents = (absolute % 100n).toString().padStart(2, "0");
  return `${sign}₹${groupIndianDigits(rupees)}.${cents}`;
}

export function formatINR(decimal: string): string {
  const amount = toPaise(decimal);
  return amount === null ? "₹—" : formatPaise(amount);
}
