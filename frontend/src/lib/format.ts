export interface CartLine {
  price_minor: number;
  quantity: number;
}

export function formatPrice(minorUnits: number, currency = "RUB"): string {
  if (!Number.isSafeInteger(minorUnits) || minorUnits < 0) {
    throw new RangeError("Price must be a non-negative integer in minor units.");
  }

  return new Intl.NumberFormat("ru-RU", {
    style: "currency",
    currency,
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  }).format(minorUnits / 100);
}

export function cartTotal(items: readonly CartLine[]): number {
  return items.reduce((total, item) => total + item.price_minor * item.quantity, 0);
}
