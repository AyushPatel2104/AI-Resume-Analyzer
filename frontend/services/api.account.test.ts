import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { CSRF_RESPONSE_HEADER } from "./csrf-token";
import { setupBrowserMock } from "./test-browser-mock";

const storage: Record<string, string> = {};

function getHeaders(call: unknown[]): Headers {
  const init = call[1] as RequestInit | undefined;
  return new Headers(init?.headers);
}

describe("account API", () => {
  beforeEach(async () => {
    vi.resetModules();
    for (const key of Object.keys(storage)) {
      delete storage[key];
    }
    setupBrowserMock(storage);
    vi.restoreAllMocks();
    const csrf = await import("./csrf-token");
    csrf.clearCsrfToken();
    const session = await import("./auth-session");
    session.markAuthSessionActive();
    csrf.setCsrfToken("csrf-account");
  });

  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it("updateUserProfile sends PATCH with CSRF and JSON body", async () => {
    const fetchMock = vi.fn().mockResolvedValue(
      new Response(
        JSON.stringify({
          id: "u1",
          email: "a@example.com",
          full_name: "Alex",
          is_active: true,
          created_at: "2020-01-01T00:00:00Z",
        }),
        { status: 200, headers: { "Content-Type": "application/json" } },
      ),
    );
    vi.stubGlobal("fetch", fetchMock);

    const { updateUserProfile } = await import("./api");
    const user = await updateUserProfile({ full_name: "Alex" });
    expect(user.full_name).toBe("Alex");
    const init = fetchMock.mock.calls[0][1] as RequestInit;
    expect(init.method).toBe("PATCH");
    expect(getHeaders(fetchMock.mock.calls[0]).get(CSRF_RESPONSE_HEADER)).toBe("csrf-account");
    const body = JSON.parse(init.body as string) as { full_name: string };
    expect(body.full_name).toBe("Alex");
    expect(init.credentials).toBe("include");
  });

  it("changePassword POSTs credentials without persisting passwords", async () => {
    const fetchMock = vi.fn().mockResolvedValue(
      new Response(null, {
        status: 204,
        headers: { [CSRF_RESPONSE_HEADER]: "csrf-rotated" },
      }),
    );
    vi.stubGlobal("fetch", fetchMock);

    const { changePassword } = await import("./api");
    await changePassword({ current_password: "Secret123", new_password: "Secret456" });
    const init = fetchMock.mock.calls[0][1] as RequestInit;
    expect(init.method).toBe("POST");
    const body = JSON.parse(init.body as string) as { current_password: string; new_password: string };
    expect(body.current_password).toBe("Secret123");
    expect(storage.access_token).toBeUndefined();
  });

  it("deleteAccount sends DELETE with password confirmation", async () => {
    const fetchMock = vi.fn().mockResolvedValue(new Response(null, { status: 204 }));
    vi.stubGlobal("fetch", fetchMock);

    const { deleteAccount } = await import("./api");
    await deleteAccount({ password: "Secret123" });
    const init = fetchMock.mock.calls[0][1] as RequestInit;
    expect(init.method).toBe("DELETE");
    const body = JSON.parse(init.body as string) as { password: string };
    expect(body.password).toBe("Secret123");
  });
});