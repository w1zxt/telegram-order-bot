import type { CartSnapshot, CheckoutPayload, Order, Product, TelegramProfile } from "./types";

export function resolveApiBaseUrl(value: string): string {
  const normalized = value.trim();
  if (!normalized) return "";

  let url: URL;
  try {
    url = new URL(normalized);
  } catch {
    throw new Error("VITE_API_BASE_URL must be an absolute HTTP or HTTPS URL.");
  }

  if (url.protocol !== "http:" && url.protocol !== "https:") {
    throw new Error("VITE_API_BASE_URL must use HTTP or HTTPS.");
  }
  if (url.username || url.password || url.search || url.hash) {
    throw new Error("VITE_API_BASE_URL must not contain credentials, query strings or fragments.");
  }

  const isLoopback = ["localhost", "127.0.0.1", "[::1]"].includes(url.hostname);
  if (url.protocol !== "https:" && !isLoopback) {
    throw new Error("VITE_API_BASE_URL must use HTTPS outside local development.");
  }

  return url.toString().replace(/\/$/, "");
}

const API_BASE_URL = resolveApiBaseUrl(import.meta.env.VITE_API_BASE_URL ?? "");

export function getTelegramInitData(): string {
  return window.Telegram?.WebApp?.initData ?? "";
}

async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  const initData = getTelegramInitData();
  if (!initData) {
    throw new Error("Открой магазин внутри Telegram, чтобы продолжить.");
  }

  const headers = new Headers(options.headers);
  headers.set("X-Telegram-Init-Data", initData);
  if (options.body && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }

  const response = await fetch(`${API_BASE_URL}${path}`, { ...options, headers });
  if (!response.ok) {
    const payload = await response.json().catch(() => ({}));
    const detail = typeof payload.detail === "string" ? payload.detail : "Не удалось выполнить запрос.";
    throw new Error(detail);
  }

  return response.json() as Promise<T>;
}

export const api = {
  me: () => request<TelegramProfile>("/api/me"),
  products: () => request<Product[]>("/api/products"),
  categories: () => request<string[]>("/api/categories"),
  cart: () => request<CartSnapshot>("/api/cart"),
  addToCart: (productId: number) =>
    request<CartSnapshot>("/api/cart/items", {
      method: "POST",
      body: JSON.stringify({ product_id: productId }),
    }),
  changeCartQuantity: (productId: number, delta: number) =>
    request<CartSnapshot>(`/api/cart/items/${productId}`, {
      method: "PATCH",
      body: JSON.stringify({ delta }),
    }),
  clearCart: () => request<CartSnapshot>("/api/cart", { method: "DELETE" }),
  createOrder: (payload: CheckoutPayload) =>
    request<Order>("/api/orders", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  orders: () => request<Order[]>("/api/orders"),
};
