import { clearAuthSession } from "@/services/auth-session";

let sessionExpiryCommitted = false;
let loginRedirectCommitted = false;

const AUTH_PAGES = new Set(["/login", "/signup"]);
const MAX_RETURN_PATH_LENGTH = 2048;

function appOrigin(): string {
  if (typeof window !== "undefined" && window.location.origin) {
    return window.location.origin;
  }
  return "http://localhost";
}

/**
 * Normalize to a same-origin relative return path, or null if unsafe.
 */
export function normalizeSafeReturnPath(path: string): string | null {
  const value = path.trim();
  if (!value || value.length > MAX_RETURN_PATH_LENGTH) return null;
  if (/[\u0000-\u001F\u007F]/.test(value)) return null;
  if (value.includes("\\")) return null;
  if (!value.startsWith("/")) return null;
  if (value.startsWith("//")) return null;

  const lowered = value.toLowerCase();
  if (lowered.includes("://")) return null;
  if (/%0a|%0d|%00/.test(lowered)) return null;
  if (lowered.includes("%2f%2f") || lowered.includes("%5c")) return null;

  let parsed: URL;
  try {
    parsed = new URL(value, appOrigin());
  } catch {
    return null;
  }

  if (parsed.origin !== appOrigin()) return null;
  if (parsed.protocol !== "http:" && parsed.protocol !== "https:") return null;
  if (parsed.username || parsed.password) return null;
  if (parsed.hostname !== new URL(appOrigin()).hostname) return null;
  if (!parsed.pathname.startsWith("/")) return null;
  if (parsed.pathname.includes("//")) return null;
  if (AUTH_PAGES.has(parsed.pathname)) return null;

  return `${parsed.pathname}${parsed.search}${parsed.hash}`;
}

/** Allow only same-origin relative app paths (no open redirects). */
export function isSafeInternalReturnPath(path: string): boolean {
  return normalizeSafeReturnPath(path) !== null;
}

export function getSafeReturnPathOrDefault(path: string, fallback = "/dashboard"): string {
  return normalizeSafeReturnPath(path) ?? fallback;
}

export function buildLoginRedirectUrl(returnPath?: string): string {
  let candidate = returnPath;
  if (candidate === undefined && typeof window !== "undefined") {
    candidate = `${window.location.pathname}${window.location.search}`;
  }
  const safe = candidate ? getSafeReturnPathOrDefault(candidate) : "/dashboard";
  return `/login?next=${encodeURIComponent(safe)}`;
}

/** Reset recovery latches after a fresh login/register session is established. */
export function resetSessionRecoveryState(): void {
  sessionExpiryCommitted = false;
  loginRedirectCommitted = false;
}

/** Test-only reset. */
export function resetSessionRecoveryForTests(): void {
  resetSessionRecoveryState();
}

export function isLoginRedirectCommitted(): boolean {
  return loginRedirectCommitted;
}

export function isSessionExpiryCommitted(): boolean {
  return sessionExpiryCommitted;
}

function isOnAuthPage(): boolean {
  if (typeof window === "undefined") return false;
  return AUTH_PAGES.has(window.location.pathname);
}

/** Navigate to login at most once per expiry chain (browser). */
export function redirectToLogin(returnPath?: string): void {
  if (typeof window === "undefined") return;
  if (loginRedirectCommitted) return;
  if (isOnAuthPage()) return;
  loginRedirectCommitted = true;
  window.location.replace(buildLoginRedirectUrl(returnPath));
}

/**
 * Central handler for credentialed API session loss (401 on protected routes).
 */
export function handleAuthenticatedSessionExpired(): void {
  if (typeof window === "undefined") return;
  if (sessionExpiryCommitted) {
    return;
  }
  sessionExpiryCommitted = true;
  clearAuthSession();
  redirectToLogin();
}