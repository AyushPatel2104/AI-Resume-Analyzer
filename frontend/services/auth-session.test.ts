import { beforeEach, describe, expect, it, vi } from "vitest";

import { setupBrowserMock } from "./test-browser-mock";

const storage: Record<string, string> = {};

describe("auth-session (B2d)", () => {
  beforeEach(() => {
    vi.resetModules();
    for (const key of Object.keys(storage)) {
      delete storage[key];
    }
    setupBrowserMock(storage);
  });

  it("never writes access tokens to localStorage", async () => {
    const session = await import("./auth-session");
    session.markAuthSessionActive();
    expect(storage.access_token).toBeUndefined();
    expect(session.hasAuthSessionHint()).toBe(true);
  });

  it("purgeLegacyClientTokens removes stale Bearer storage", async () => {
    storage.access_token = "old.jwt";
    const session = await import("./auth-session");
    session.purgeLegacyClientTokens();
    expect(storage.access_token).toBeUndefined();
  });
});