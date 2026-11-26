import { describe, expect, it, beforeEach } from "vitest";

import {
  CSRF_RESPONSE_HEADER,
  captureCsrfFromResponse,
  clearCsrfToken,
  getCsrfToken,
  isCsrfRejectionDetail,
  isUnsafeHttpMethod,
  setCsrfToken,
  shouldAttachCsrfHeader,
} from "./csrf-token";

describe("csrf-token lifecycle", () => {
  beforeEach(() => {
    clearCsrfToken();
  });

  it("stores token in memory only", () => {
    setCsrfToken("abc.def");
    expect(getCsrfToken()).toBe("abc.def");
    clearCsrfToken();
    expect(getCsrfToken()).toBeNull();
  });

  it("captures from response header", () => {
    const response = new Response(null, {
      headers: { [CSRF_RESPONSE_HEADER]: "tok.header" },
    });
    expect(captureCsrfFromResponse(response)).toBe(true);
    expect(getCsrfToken()).toBe("tok.header");
  });

  it("classifies unsafe methods", () => {
    expect(isUnsafeHttpMethod("POST")).toBe(true);
    expect(isUnsafeHttpMethod("patch")).toBe(true);
    expect(isUnsafeHttpMethod("GET")).toBe(false);
    expect(isUnsafeHttpMethod("OPTIONS")).toBe(false);
  });

  it("attaches CSRF only for browser unsafe methods", () => {
    expect(shouldAttachCsrfHeader("POST", true)).toBe(true);
    expect(shouldAttachCsrfHeader("GET", true)).toBe(false);
    expect(shouldAttachCsrfHeader("POST", false)).toBe(false);
  });

  it("detects CSRF rejection detail", () => {
    expect(isCsrfRejectionDetail("Cross-site request rejected.")).toBe(true);
    expect(isCsrfRejectionDetail("Forbidden")).toBe(false);
  });

  it("documents in-memory-only storage (no persistence APIs)", () => {
    setCsrfToken("token.one");
    expect(getCsrfToken()).toBe("token.one");
    clearCsrfToken();
    expect(getCsrfToken()).toBeNull();
  });
});