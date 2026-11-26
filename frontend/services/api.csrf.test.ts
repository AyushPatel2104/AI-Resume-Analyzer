import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { CSRF_RESPONSE_HEADER } from "./csrf-token";
import { authUserResponse, setupBrowserMock } from "./test-browser-mock";

const storage: Record<string, string> = {};

async function csrfModule() {
  return import("./csrf-token");
}

async function sessionModule() {
  return import("./auth-session");
}

function getHeaders(call: unknown[]): Headers {
  const init = call[1] as RequestInit | undefined;
  return new Headers(init?.headers);
}

function csrf403Response(): Response {
  return new Response(JSON.stringify({ detail: "Cross-site request rejected." }), {
    status: 403,
    headers: { "Content-Type": "application/json" },
  });
}

function meOkResponse(): Response {
  return new Response(
    JSON.stringify({
      id: "user-1",
      email: "a@example.com",
      full_name: null,
      is_active: true,
      created_at: "2020-01-01T00:00:00Z",
    }),
    { status: 200, headers: { "Content-Type": "application/json" } },
  );
}

describe("api cookie-only CSRF integration", () => {
  beforeEach(async () => {
    vi.resetModules();
    for (const key of Object.keys(storage)) {
      delete storage[key];
    }
    setupBrowserMock(storage);
    vi.restoreAllMocks();
    (await csrfModule()).clearCsrfToken();
  });

  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it("login establishes session without persisting access token in localStorage", async () => {
    const fetchMock = vi.fn().mockResolvedValue(authUserResponse("csrf.login"));
    vi.stubGlobal("fetch", fetchMock);

    const { loginUser } = await import("./api");
    await loginUser({ email: "a@example.com", password: "Secret123" });
    expect((await csrfModule()).getCsrfToken()).toBe("csrf.login");
    expect(storage.access_token).toBeUndefined();
    const headers = getHeaders(fetchMock.mock.calls[0]);
    expect(headers.get("Authorization")).toBeNull();
    expect((fetchMock.mock.calls[0][1] as RequestInit).credentials).toBe("include");
  });

  it("register establishes session without persisting access token in localStorage", async () => {
    const fetchMock = vi
      .fn()
      .mockResolvedValue(
        new Response(
          JSON.stringify({
            access_token: "jwt.reg",
            token_type: "bearer",
            user: {
              id: "user-2",
              email: "reg@example.com",
              full_name: "Reg",
              is_active: true,
              created_at: "2020-01-01T00:00:00Z",
            },
          }),
          {
            status: 201,
            headers: { [CSRF_RESPONSE_HEADER]: "csrf.register", "Content-Type": "application/json" },
          },
        ),
      );
    vi.stubGlobal("fetch", fetchMock);

    const { registerUser } = await import("./api");
    await registerUser({ email: "reg@example.com", password: "Secret123", full_name: "Reg" });
    expect(storage.access_token).toBeUndefined();
    expect((await csrfModule()).getCsrfToken()).toBe("csrf.register");
  });

  it("authenticated GET uses credentials and does not attach CSRF", async () => {
    (await sessionModule()).markAuthSessionActive();
    (await csrfModule()).setCsrfToken("csrf.unsafe");
    const fetchMock = vi.fn().mockResolvedValue(new Response(JSON.stringify([]), { status: 200 }));
    vi.stubGlobal("fetch", fetchMock);

    const { fetchJobs } = await import("./api");
    await fetchJobs();

    expect(getHeaders(fetchMock.mock.calls[0]).get(CSRF_RESPONSE_HEADER)).toBeNull();
    expect(getHeaders(fetchMock.mock.calls[0]).get("Authorization")).toBeNull();
    expect((fetchMock.mock.calls[0][1] as RequestInit).credentials).toBe("include");
  });

  it("unsafe requests refresh CSRF when in-memory token is missing", async () => {
    (await sessionModule()).markAuthSessionActive();
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(
        new Response(JSON.stringify({ status: "ok" }), {
          status: 200,
          headers: { [CSRF_RESPONSE_HEADER]: "csrf.refreshed" },
        }),
      )
      .mockResolvedValueOnce(new Response(null, { status: 204 }));
    vi.stubGlobal("fetch", fetchMock);

    const { deleteJob } = await import("./api");
    await deleteJob("job-1");

    expect(String(fetchMock.mock.calls[0][0])).toContain("/auth/csrf");
    expect(getHeaders(fetchMock.mock.calls[1]).get(CSRF_RESPONSE_HEADER)).toBe("csrf.refreshed");
  });

  it("unsafe requests attach the CSRF token", async () => {
    (await csrfModule()).setCsrfToken("csrf.up");
    const fetchMock = vi.fn().mockResolvedValue(new Response(null, { status: 204 }));
    vi.stubGlobal("fetch", fetchMock);

    const { deleteJob } = await import("./api");
    await deleteJob("job-1");
    expect(getHeaders(fetchMock.mock.calls[0]).get(CSRF_RESPONSE_HEADER)).toBe("csrf.up");
  });

  it("failed CSRF refresh prevents unsafe request from being sent", async () => {
    const fetchMock = vi.fn().mockResolvedValue(new Response(null, { status: 401 }));
    vi.stubGlobal("fetch", fetchMock);

    const { deleteJob, SessionSecurityError } = await import("./api");
    await expect(deleteJob("job-1")).rejects.toBeInstanceOf(SessionSecurityError);
    expect(fetchMock.mock.calls.some((c) => String(c[0]).endsWith("/jobs/job-1"))).toBe(false);
  });

  it("logout success clears frontend authentication and CSRF state", async () => {
    (await sessionModule()).markAuthSessionActive();
    storage.access_token = "legacy";
    (await csrfModule()).setCsrfToken("csrf.logout");
    const fetchMock = vi.fn().mockResolvedValue(new Response(null, { status: 204 }));
    vi.stubGlobal("fetch", fetchMock);

    const { logoutUser, hasClientSession } = await import("./api");
    await logoutUser();
    expect(storage.access_token).toBeUndefined();
    expect((await csrfModule()).getCsrfToken()).toBeNull();
    expect(hasClientSession()).toBe(false);
  });

  it("logout failure preserves session state", async () => {
    (await sessionModule()).markAuthSessionActive();
    (await csrfModule()).setCsrfToken("csrf.logout");
    const fetchMock = vi.fn().mockResolvedValue(csrf403Response());
    vi.stubGlobal("fetch", fetchMock);

    const { logoutUser, hasClientSession, SessionSecurityError } = await import("./api");
    await expect(logoutUser()).rejects.toBeInstanceOf(SessionSecurityError);
    expect(hasClientSession()).toBe(true);
    expect((await csrfModule()).getCsrfToken()).toBe("csrf.logout");
  });

  it("logout performs no more than one explicitly permitted retry", async () => {
    (await sessionModule()).markAuthSessionActive();
    (await csrfModule()).setCsrfToken("csrf.stale");
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(csrf403Response())
      .mockResolvedValueOnce(
        new Response(JSON.stringify({ status: "ok" }), {
          status: 200,
          headers: { [CSRF_RESPONSE_HEADER]: "csrf.new" },
        }),
      )
      .mockResolvedValueOnce(new Response(null, { status: 204 }));
    vi.stubGlobal("fetch", fetchMock);

    const { logoutUser } = await import("./api");
    await logoutUser();

    const logoutCalls = fetchMock.mock.calls.filter((c) => String(c[0]).endsWith("/auth/logout"));
    expect(logoutCalls).toHaveLength(2);
  });

  it("non-idempotent POST is not automatically retried after CSRF 403", async () => {
    (await csrfModule()).setCsrfToken("csrf.stale");
    const fetchMock = vi.fn().mockResolvedValue(csrf403Response());
    vi.stubGlobal("fetch", fetchMock);

    const { createJob, SessionSecurityError } = await import("./api");
    await expect(
      createJob({
        title: "Engineer",
        job_description: "Long enough description for validation.",
      }),
    ).rejects.toBeInstanceOf(SessionSecurityError);

    const jobPosts = fetchMock.mock.calls.filter(
      (c) => String(c[0]).endsWith("/jobs") && (c[1] as RequestInit | undefined)?.method === "POST",
    );
    expect(jobPosts).toHaveLength(1);
  });

  it("legacy localStorage access token alone cannot establish authenticated session", async () => {
    storage.access_token = "stale.jwt";
    const fetchMock = vi.fn().mockResolvedValue(new Response(null, { status: 401 }));
    vi.stubGlobal("fetch", fetchMock);

    const { bootstrapClientSession, hasClientSession } = await import("./api");
    const ok = await bootstrapClientSession();
    expect(ok).toBe(false);
    expect(hasClientSession()).toBe(false);
    expect(storage.access_token).toBeUndefined();
    expect(String(fetchMock.mock.calls[0][0])).toContain("/auth/me");
    expect(getHeaders(fetchMock.mock.calls[0]).get("Authorization")).toBeNull();
  });

  it("missing cookie session is handled gracefully on bootstrap", async () => {
    const fetchMock = vi.fn().mockResolvedValue(new Response(JSON.stringify({ detail: "Unauthorized" }), { status: 401 }));
    vi.stubGlobal("fetch", fetchMock);

    const { bootstrapClientSession } = await import("./api");
    expect(await bootstrapClientSession()).toBe(false);
  });

  it("FormData upload does not force Content-Type", async () => {
    (await csrfModule()).setCsrfToken("csrf.up");
    const fetchMock = vi.fn().mockResolvedValue(
      new Response(JSON.stringify({ id: "r1" }), { status: 201, headers: { "Content-Type": "application/json" } }),
    );
    vi.stubGlobal("fetch", fetchMock);

    const { uploadResume } = await import("./api");
    await uploadResume(new File(["x"], "r.docx"));

    const headers = getHeaders(fetchMock.mock.calls[0]);
    expect(headers.get("Content-Type")).toBeNull();
    expect(headers.get(CSRF_RESPONSE_HEADER)).toBe("csrf.up");
  });

  it("coordinates concurrent CSRF refresh into a single request", async () => {
    let csrfHits = 0;
    const fetchMock = vi.fn().mockImplementation((url: string) => {
      if (String(url).includes("/auth/csrf")) {
        csrfHits += 1;
        return Promise.resolve(
          new Response(JSON.stringify({ status: "ok" }), {
            status: 200,
            headers: { [CSRF_RESPONSE_HEADER]: "csrf.shared" },
          }),
        );
      }
      return Promise.resolve(meOkResponse());
    });
    vi.stubGlobal("fetch", fetchMock);

    const { refreshCsrfToken } = await import("./api");
    const [a, b] = await Promise.all([refreshCsrfToken(), refreshCsrfToken()]);
    expect(a).toBe(true);
    expect(b).toBe(true);
    expect(csrfHits).toBe(1);
    expect((await csrfModule()).getCsrfToken()).toBe("csrf.shared");
  });

  it("bootstrapClientSession loads CSRF from GET /auth/csrf when needed", async () => {
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(meOkResponse())
      .mockResolvedValueOnce(
        new Response(JSON.stringify({ status: "ok" }), {
          status: 200,
          headers: { [CSRF_RESPONSE_HEADER]: "csrf.boot" },
        }),
      );
    vi.stubGlobal("fetch", fetchMock);

    const { bootstrapClientSession } = await import("./api");
    expect(await bootstrapClientSession()).toBe(true);
    expect((await csrfModule()).getCsrfToken()).toBe("csrf.boot");
  });
});