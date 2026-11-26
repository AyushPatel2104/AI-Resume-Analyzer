import { vi } from "vitest";

export type LocationMock = {
  pathname: string;
  search: string;
  origin: string;
  hostname: string;
  host: string;
  replace: ReturnType<typeof vi.fn>;
};

export function setupBrowserMock(storage: Record<string, string> = {}, location?: Partial<LocationMock>): LocationMock {
  let documentCookie = "";
  const hostname = "localhost";
  const loc: LocationMock = {
    pathname: location?.pathname ?? "/dashboard",
    search: location?.search ?? "",
    origin: location?.origin ?? "http://localhost:3000",
    hostname: location?.hostname ?? hostname,
    host: location?.host ?? `${hostname}:3000`,
    replace: location?.replace ?? vi.fn(),
  };
  vi.stubGlobal("document", {
    get cookie() {
      return documentCookie;
    },
    set cookie(value: string) {
      documentCookie = value;
    },
  });
  vi.stubGlobal("window", {
    localStorage: {
      getItem: (key: string) => storage[key] ?? null,
      setItem: (key: string, value: string) => {
        storage[key] = value;
      },
      removeItem: (key: string) => {
        delete storage[key];
      },
    },
    location: loc,
    document: globalThis.document,
  });
  return loc;
}

export function authUserResponse(csrf: string) {
  return new Response(
    JSON.stringify({
      access_token: "jwt.test",
      token_type: "bearer",
      user: {
        id: "user-1",
        email: "a@example.com",
        full_name: null,
        is_active: true,
        created_at: "2020-01-01T00:00:00Z",
      },
    }),
    {
      status: 200,
      headers: { "X-CSRF-Token": csrf, "Content-Type": "application/json" },
    },
  );
}