import { describe, expect, it } from "vitest";
import { cartTotal, formatPrice } from "./format";

describe("ShopBot formatting utilities", () => {
  it("formats minor currency units for the storefront", () => {
    const result = formatPrice(1234, "RUB");
    expect(result).toContain("12,34");
    expect(result).toContain("₽");
  });

  it("calculates cart totals from price snapshots and quantities", () => {
    expect(
      cartTotal([
        { price_minor: 1200, quantity: 2 },
        { price_minor: 350, quantity: 3 },
      ]),
    ).toBe(3450);
  });
});
