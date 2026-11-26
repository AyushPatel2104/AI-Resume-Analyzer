import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { setupBrowserMock } from "./test-browser-mock";

const storage: Record<string, string> = {};

describe("downloadResumeFile", () => {
  beforeEach(async () => {
    vi.resetModules();
    for (const key of Object.keys(storage)) delete storage[key];
    setupBrowserMock(storage);
    vi.restoreAllMocks();
    const csrf = await import("./csrf-token");
    csrf.clearCsrfToken();
    const session = await import("./auth-session");
    session.markAuthSessionActive();
    csrf.setCsrfToken("csrf-download");
  });

  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it("downloads blob with sanitized filename via credentialed GET", async () => {
    const blob = new Blob(["pdf-bytes"], { type: "application/pdf" });
    const fetchMock = vi.fn().mockResolvedValue(
      new Response(blob, {
        status: 200,
        headers: {
          "Content-Disposition": 'attachment; filename="engineer resume.pdf"',
        },
      }),
    );
    vi.stubGlobal("fetch", fetchMock);
    const appendChild = vi.fn();
    const removeChild = vi.fn();
    const anchor = {
      href: "",
      download: "",
      rel: "",
      click: vi.fn(),
      remove: vi.fn(),
    };
    const createElement = vi.fn(() => anchor);
    vi.stubGlobal("document", {
      ...globalThis.document,
      body: { appendChild, removeChild },
      createElement,
    });

    const { downloadResumeFile } = await import("./api");
    await downloadResumeFile("resume-1", "fallback.pdf", ".pdf");

    const init = fetchMock.mock.calls[0][1] as RequestInit;
    expect(String(fetchMock.mock.calls[0][0])).toContain("/resumes/resume-1/file");
    expect(init.method).toBeUndefined();
    expect(init.credentials).toBe("include");
    expect(anchor.click).toHaveBeenCalled();
    expect(anchor.download).toBe("engineer resume.pdf");
  });

  it("maps 404 to user-safe error", async () => {
    const fetchMock = vi.fn().mockResolvedValue(
      new Response(JSON.stringify({ detail: "Original file not available." }), {
        status: 404,
        headers: { "Content-Type": "application/json" },
      }),
    );
    vi.stubGlobal("fetch", fetchMock);
    const { downloadResumeFile } = await import("./api");
    await expect(downloadResumeFile("resume-2", "x.pdf")).rejects.toThrow("Original file not available.");
  });
});