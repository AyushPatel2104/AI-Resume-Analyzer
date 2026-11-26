import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { setupBrowserMock } from "./test-browser-mock";

const storage: Record<string, string> = {};

async function csrfModule() {
  return import("./csrf-token");
}

async function sessionModule() {
  return import("./auth-session");
}

function unauthorizedResponse(): Response {
  return new Response(JSON.stringify({ detail: "Invalid or expired token." }), {
    status: 401,
    headers: { "Content-Type": "application/json" },
  });
}

describe("session recovery (M1)", () => {
  let location: ReturnType<typeof setupBrowserMock>;

  beforeEach(async () => {
    vi.resetModules();
    for (const key of Object.keys(storage)) {
      delete storage[key];
    }
    location = setupBrowserMock(storage, { pathname: "/dashboard", search: "?tab=1" });
    vi.restoreAllMocks();
    (await csrfModule()).clearCsrfToken();
    const recovery = await import("./session-recovery");
    recovery.resetSessionRecoveryForTests();
  });

  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it("authenticated API 401 clears frontend session state", async () => {
    (await sessionModule()).markAuthSessionActive();
    const fetchMock = vi.fn().mockResolvedValue(unauthorizedResponse());
    vi.stubGlobal("fetch", fetchMock);

    const { fetchJobs, hasClientSession } = await import("./api");
    await expect(fetchJobs()).rejects.toThrow();
    expect(hasClientSession()).toBe(false);
  });

  it("authenticated API 401 clears CSRF state", async () => {
    (await csrfModule()).setCsrfToken("csrf.live");
    const fetchMock = vi.fn().mockResolvedValue(unauthorizedResponse());
    vi.stubGlobal("fetch", fetchMock);

    const { fetchJobs } = await import("./api");
    await expect(fetchJobs()).rejects.toThrow();
    expect((await csrfModule()).getCsrfToken()).toBeNull();
  });

  it("authenticated API 401 redirects to login", async () => {
    (await sessionModule()).markAuthSessionActive();
    const fetchMock = vi.fn().mockResolvedValue(unauthorizedResponse());
    vi.stubGlobal("fetch", fetchMock);

    const { fetchJobs } = await import("./api");
    await expect(fetchJobs()).rejects.toThrow();
    expect(location.replace).toHaveBeenCalledOnce();
    expect(String(location.replace.mock.calls[0][0])).toMatch(/^\/login\?next=/);
  });

  it("preserves current internal pathname and query safely", async () => {
    const recovery = await import("./session-recovery");
    const url = recovery.buildLoginRedirectUrl("/dashboard/jobs?sort=title");
    expect(url).toBe(`/login?next=${encodeURIComponent("/dashboard/jobs?sort=title")}`);
    const fetchMock = vi.fn().mockResolvedValue(unauthorizedResponse());
    vi.stubGlobal("fetch", fetchMock);
    const { fetchJobs } = await import("./api");
    await expect(fetchJobs()).rejects.toThrow();
    expect(location.replace).toHaveBeenCalledWith(
      `/login?next=${encodeURIComponent("/dashboard?tab=1")}`,
    );
  });

  it("rejects external and protocol-relative redirect destinations", async () => {
    const recovery = await import("./session-recovery");
    expect(recovery.isSafeInternalReturnPath("//evil.example")).toBe(false);
    expect(recovery.isSafeInternalReturnPath("https://evil.example/phish")).toBe(false);
    expect(recovery.isSafeInternalReturnPath("/login")).toBe(false);
    expect(recovery.buildLoginRedirectUrl("//evil.example")).toBe(
      `/login?next=${encodeURIComponent("/dashboard")}`,
    );
  });

  it("rejects backslash, encoded protocol-relative, and control-character return paths", async () => {
    const recovery = await import("./session-recovery");
    const reject = [
      "/\\evil.example",
      "/\\\\evil.example",
      "/\\evil.example",
      "/%2F%2Fevil.example",
      "/dashboard%0d%0a//evil.example",
      "/dashboard\u0001",
      "https://evil.example",
      "javascript:alert(1)",
      "/signup",
      "/login?foo=1",
    ];
    for (const path of reject) {
      expect(recovery.isSafeInternalReturnPath(path)).toBe(false);
    }
    expect(recovery.getSafeReturnPathOrDefault("/\\evil.example")).toBe("/dashboard");
    expect(recovery.getSafeReturnPathOrDefault("/dashboard/jobs?sort=title")).toBe(
      "/dashboard/jobs?sort=title",
    );
    expect(recovery.normalizeSafeReturnPath("/dashboard#reports")).toBe("/dashboard#reports");
  });

  it("parsed return paths stay on the application origin", async () => {
    const recovery = await import("./session-recovery");
    const internal = recovery.normalizeSafeReturnPath("/dashboard?tab=1");
    expect(internal).toBe("/dashboard?tab=1");
    expect(recovery.buildLoginRedirectUrl(internal!)).toBe(
      `/login?next=${encodeURIComponent("/dashboard?tab=1")}`,
    );
    expect(recovery.isSafeInternalReturnPath("@evil.example")).toBe(false);
    expect(recovery.isSafeInternalReturnPath("/@evil")).toBe(true);
  });

  it("login 401 does not trigger session-expiry redirect", async () => {
    (await sessionModule()).markAuthSessionActive();
    const fetchMock = vi.fn().mockResolvedValue(unauthorizedResponse());
    vi.stubGlobal("fetch", fetchMock);

    const { loginUser } = await import("./api");
    await expect(loginUser({ email: "a@x.com", password: "Secret123" })).rejects.toThrow();
    expect(location.replace).not.toHaveBeenCalled();
    expect((await sessionModule()).hasAuthSessionHint()).toBe(true);
  });

  it("registration 401 does not trigger session-expiry redirect", async () => {
    (await sessionModule()).markAuthSessionActive();
    const fetchMock = vi.fn().mockResolvedValue(unauthorizedResponse());
    vi.stubGlobal("fetch", fetchMock);

    const { registerUser } = await import("./api");
    await expect(
      registerUser({ email: "n@x.com", password: "Secret123", full_name: "N" }),
    ).rejects.toThrow();
    expect(location.replace).not.toHaveBeenCalled();
  });

  it("public health 401 does not trigger session cleanup", async () => {
    (await sessionModule()).markAuthSessionActive();
    (await csrfModule()).setCsrfToken("csrf.x");
    const fetchMock = vi.fn().mockResolvedValue(unauthorizedResponse());
    vi.stubGlobal("fetch", fetchMock);

    const { checkApiHealth } = await import("./api");
    const ok = await checkApiHealth();
    expect(ok).toBe(false);
    expect((await sessionModule()).hasAuthSessionHint()).toBe(true);
    expect(location.replace).not.toHaveBeenCalled();
  });

  it("logout failure does not trigger duplicate session-expiry handling", async () => {
    (await sessionModule()).markAuthSessionActive();
    (await csrfModule()).setCsrfToken("csrf.logout");
    const fetchMock = vi.fn().mockResolvedValue(unauthorizedResponse());
    vi.stubGlobal("fetch", fetchMock);

    const { logoutUser } = await import("./api");
    await expect(logoutUser()).rejects.toThrow();
    expect(location.replace).not.toHaveBeenCalled();
    expect((await sessionModule()).hasAuthSessionHint()).toBe(true);
  });

  it("multiple simultaneous 401 responses cause only one redirect", async () => {
    (await sessionModule()).markAuthSessionActive();
    const fetchMock = vi.fn().mockResolvedValue(unauthorizedResponse());
    vi.stubGlobal("fetch", fetchMock);

    const { fetchJobs, fetchResumes } = await import("./api");
    await Promise.allSettled([fetchJobs(), fetchResumes()]);
    expect(location.replace).toHaveBeenCalledOnce();
  });

  it("a delayed successful response does not restore an expired session", async () => {
    (await sessionModule()).markAuthSessionActive();
    let resolveSecond: (v: Response) => void = () => {};
    const second = new Promise<Response>((resolve) => {
      resolveSecond = resolve;
    });
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(unauthorizedResponse())
      .mockImplementationOnce(() => second);
    vi.stubGlobal("fetch", fetchMock);

    const api = await import("./api");
    await expect(api.fetchJobs()).rejects.toThrow();
    expect(api.hasClientSession()).toBe(false);

    resolveSecond(new Response(JSON.stringify([]), { status: 200 }));
    await api.fetchResumes();
    expect(api.hasClientSession()).toBe(false);
    expect(location.replace).toHaveBeenCalledOnce();
  });

  it("CSRF 403 retry behavior remains unchanged for idempotent logout", async () => {
    (await sessionModule()).markAuthSessionActive();
    (await csrfModule()).setCsrfToken("csrf.stale");
    const csrf403 = new Response(JSON.stringify({ detail: "Cross-site request rejected." }), {
      status: 403,
      headers: { "Content-Type": "application/json" },
    });
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(csrf403)
      .mockResolvedValueOnce(
        new Response(JSON.stringify({ status: "ok" }), {
          status: 200,
          headers: { "X-CSRF-Token": "csrf.new" },
        }),
      )
      .mockResolvedValueOnce(new Response(null, { status: 204 }));
    vi.stubGlobal("fetch", fetchMock);

    const { logoutUser } = await import("./api");
    await logoutUser();
    const logoutCalls = fetchMock.mock.calls.filter((c) => String(c[0]).endsWith("/auth/logout"));
    expect(logoutCalls).toHaveLength(2);
    expect(location.replace).not.toHaveBeenCalled();
  });
});