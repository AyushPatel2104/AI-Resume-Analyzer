import { clearCsrfToken } from "@/services/csrf-token";

/** Legacy client storage key — removed in B2d; only cleared, never written. */
const LEGACY_STORAGE_KEY = "access_token";

let sessionActive = false;

function isBrowser(): boolean {
  return typeof window !== "undefined";
}

/** Clears any pre-B2d Bearer token the browser may still have in localStorage. */
export function purgeLegacyClientTokens(): void {
  if (!isBrowser()) return;
  try {
    window.localStorage.removeItem(LEGACY_STORAGE_KEY);
  } catch {
    /* ignore quota / private mode */
  }
}

/** Marks the tab as authenticated after cookie-backed `/auth/me` or login/register. */
export function markAuthSessionActive(): void {
  if (!isBrowser()) return;
  sessionActive = true;
  purgeLegacyClientTokens();
}

/** Frontend session hint only — HttpOnly auth lives on the API host. */
export function hasAuthSessionHint(): boolean {
  if (!isBrowser()) return false;
  return sessionActive;
}

export function clearAuthSession(): void {
  if (!isBrowser()) return;
  sessionActive = false;
  purgeLegacyClientTokens();
  clearCsrfToken();
}