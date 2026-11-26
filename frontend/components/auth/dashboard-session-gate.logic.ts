export type DashboardGatePhase = "verifying" | "redirecting" | "ready";

export function resolveDashboardGatePhase(ready: boolean, redirecting: boolean): DashboardGatePhase {
  if (ready) return "ready";
  if (redirecting) return "redirecting";
  return "verifying";
}

export function shouldRenderDashboardChildren(phase: DashboardGatePhase): boolean {
  return phase === "ready";
}

/** Spinner uses CSS `motion-reduce:animate-none` for prefers-reduced-motion (no extra runtime logic). */
export function sessionSpinnerClassNames(): string {
  return "size-10 text-primary animate-spin motion-reduce:animate-none";
}