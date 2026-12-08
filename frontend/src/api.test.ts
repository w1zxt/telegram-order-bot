import { describe, expect, it } from "vitest";
import { resolveApiBaseUrl } from "./api";

describe("ShopBot API configuration", () => {
  it("uses the same-origin API when no base URL is configured", () => {
    expect(resolveApiBaseUrl("")).toBe("");
  });

  it("normalizes an absolute HTTPS API URL", () => {
    expect(resolveApiBaseUrl("https://api.example.com/")).toBe("https://api.example.com");
  });

  it("rejects non-HTTP API base URLs", () => {
    expect(() => resolveApiBaseUrl("ftp://api.example.com")).toThrow();
  });
});


describe("ShopBot API transport security", () => {
  it("allows plain HTTP only for local development", () => {
    expect(resolveApiBaseUrl("http://localhost:8000/")).toBe("http://localhost:8000");
    expect(resolveApiBaseUrl("http://127.0.0.1:8000/")).toBe("http://127.0.0.1:8000");
    expect(resolveApiBaseUrl("http://[::1]:8000/")).toBe("http://[::1]:8000");
    expect(() => resolveApiBaseUrl("http://api.example.com")).toThrow();
  });

  it("rejects embedded credentials, query strings and fragments", () => {
    expect(() => resolveApiBaseUrl("https://user:password@api.example.com")).toThrow();
    expect(() => resolveApiBaseUrl("https://api.example.com?token=secret")).toThrow();
    expect(() => resolveApiBaseUrl("https://api.example.com#fragment")).toThrow();
  });
});
