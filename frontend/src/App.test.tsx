import { act } from "react";
import { createRoot } from "react-dom/client";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { api, getTelegramInitData } from "./api";
import type { CartSnapshot, Order, Product, TelegramProfile } from "./types";
import App from "./App";

vi.mock("./api", () => ({
  api: {
    me: vi.fn(),
    products: vi.fn(),
    cart: vi.fn(),
    orders: vi.fn(),
    addToCart: vi.fn(),
    changeCartQuantity: vi.fn(),
    clearCart: vi.fn(),
    createOrder: vi.fn(),
  },
  getTelegramInitData: vi.fn(() => ""),
}));

describe("ShopBot storefront", () => {
  let container: HTMLDivElement | undefined;

  beforeEach(() => {
    (globalThis as typeof globalThis & { IS_REACT_ACT_ENVIRONMENT: boolean }).IS_REACT_ACT_ENVIRONMENT = true;
    vi.clearAllMocks();
    vi.mocked(getTelegramInitData).mockReturnValue("");
  });

  afterEach(() => {
    container?.remove();
    container = undefined;
  });

  it("shows the sample catalog and explains Telegram-only checkout", async () => {
    container = document.createElement("div");
    document.body.append(container);
    const root = createRoot(container);

    await act(async () => {
      root.render(<App />);
    });

    expect(container.textContent).toContain("Кофейный набор");
    expect(container.textContent).toContain("Открой магазин в Telegram");
    expect(container.textContent).toContain("Корзина");

    await act(async () => {
      root.unmount();
    });
  });

  it("shows a confirmed order even when a follow-up refresh would fail", async () => {
    const product: Product = {
      id: 1,
      name: "Blue mug",
      description: "Ceramic cup",
      price_minor: 1200,
      category: "Home",
    };
    const cart: CartSnapshot = {
      items: [
        {
          id: 1,
          name: "Blue mug",
          price_minor: 1200,
          quantity: 1,
          subtotal_minor: 1200,
        },
      ],
      total_minor: 1200,
    };
    const profile: TelegramProfile = {
      id: 123,
      username: "buyer",
      first_name: "Buyer",
    };
    const order: Order = {
      id: 42,
      customer_name: "Buyer",
      phone: "+100000000",
      note: "",
      status: "pending",
      total_minor: 1200,
      created_at: "2026-12-09 12:00:00",
      items: [
        {
          product_id: 1,
          product_name: "Blue mug",
          unit_price_minor: 1200,
          quantity: 1,
        },
      ],
    };

    vi.mocked(getTelegramInitData).mockReturnValue("signed-init-data");
    vi.mocked(api.products).mockResolvedValue([product]);
    vi.mocked(api.cart)
      .mockResolvedValueOnce(cart)
      .mockRejectedValueOnce(new Error("cart refresh failed"));
    vi.mocked(api.orders)
      .mockResolvedValueOnce([])
      .mockRejectedValueOnce(new Error("history refresh failed"));
    vi.mocked(api.me).mockResolvedValue(profile);
    vi.mocked(api.createOrder).mockResolvedValue(order);

    container = document.createElement("div");
    document.body.append(container);
    const root = createRoot(container);

    await act(async () => {
      root.render(<App />);
      await new Promise((resolve) => setTimeout(resolve, 0));
    });

    const cartTab = container.querySelectorAll<HTMLButtonElement>(".nav-tab")[1];
    await act(async () => {
      cartTab.click();
    });

    const form = container.querySelector<HTMLFormElement>(".checkout-form");
    expect(form).not.toBeNull();

    await act(async () => {
      form?.dispatchEvent(new Event("submit", { bubbles: true, cancelable: true }));
      await new Promise((resolve) => setTimeout(resolve, 0));
    });

    expect(api.createOrder).toHaveBeenCalledTimes(1);
    expect(api.cart).toHaveBeenCalledTimes(1);
    expect(api.orders).toHaveBeenCalledTimes(1);
    expect(container.textContent).toContain("Заказ #42 отправлен продавцу");
    expect(container.textContent).toContain("Заказ #42");
    expect(container.querySelector(".error-banner")).toBeNull();

    await act(async () => {
      root.unmount();
    });
  });
});
