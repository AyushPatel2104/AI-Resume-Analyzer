import { describe, expect, it } from "vitest";

import {
  resolveDashboardGatePhase,
  sessionSpinnerClassNames,
  shouldRenderDashboardChildren,
} from "./dashboard-session-gate.logic";

describe("dashboard session gate (loading UX)", () => {
  it("shows verifying phase while bootstrap is pending", () => {
    expect(resolveDashboardGatePhase(false, false)).toBe("verifying");
    expect(shouldRenderDashboardChildren("verifying")).toBe(false);
  });

  it("does not render private dashboard children before verification", () => {
    expect(shouldRenderDashboardChildren("verifying")).toBe(false);
    expect(shouldRenderDashboardChildren("redirecting")).toBe(false);
  });

  it("renders dashboard children only after successful bootstrap", () => {
    expect(resolveDashboardGatePhase(true, false)).toBe("ready");
    expect(shouldRenderDashboardChildren("ready")).toBe(true);
  });

  it("enters redirecting phase on failed bootstrap without ready state", () => {
    expect(resolveDashboardGatePhase(false, true)).toBe("redirecting");
    expect(shouldRenderDashboardChildren("redirecting")).toBe(false);
  });

  it("redirecting phase does not leave the user in ready/dashboard state", () => {
    const phase = resolveDashboardGatePhase(false, true);
    expect(phase).not.toBe("ready");
    expect(shouldRenderDashboardChildren(phase)).toBe(false);
  });

  it("includes reduced-motion-safe spinner classes", () => {
    const classes = sessionSpinnerClassNames();
    expect(classes).toContain("motion-reduce:animate-none");
    expect(classes).toContain("animate-spin");
  });

  it("ready state takes precedence over redirecting flag", () => {
    expect(resolveDashboardGatePhase(true, true)).toBe("ready");
  });
});