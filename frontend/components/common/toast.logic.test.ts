import { describe, expect, it } from "vitest";

import { applyToastUpdate } from "./ToastProvider";

describe("toast queue", () => {
  it("replaces duplicate ids instead of stacking", () => {
    const base = [{ id: "a", message: "one", variant: "info" as const, durationMs: 1000 }];
    const next = applyToastUpdate(base, { id: "a", message: "two", variant: "error", durationMs: 1000 }, "a");
    expect(next).toHaveLength(1);
    expect(next[0]?.message).toBe("two");
    expect(next[0]?.variant).toBe("error");
  });
});