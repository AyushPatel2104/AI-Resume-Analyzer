/**
 * In-memory CSRF token for cookie-authenticated unsafe API requests (C3b).
 *
 * Limitation: each browser tab has its own JavaScript heap; tokens are not shared
 * across tabs. After login in one tab, another tab must refresh via GET /auth/csrf
 * on first unsafe request or dashboard session bootstrap.
 */

export const CSRF_RESPONSE_HEADER = "X-CSRF-Token";

const CSRF_REJECTION = "Cross-site request rejected.";

let csrfToken: string | null = null;

export function getCsrfToken(): string | null {
  return csrfToken;
}

export function setCsrfToken(token: string | null | undefined): void {
  csrfToken = token?.trim() ? token.trim() : null;
}

export function clearCsrfToken(): void {
  csrfToken = null;
}

export function captureCsrfFromResponse(response: Response): boolean {
  const header = response.headers.get(CSRF_RESPONSE_HEADER);
  if (!header?.trim()) return false;
  setCsrfToken(header);
  return true;
}

export function isUnsafeHttpMethod(method: string | undefined): boolean {
  const normalized = (method ?? "GET").toUpperCase();
  return normalized === "POST" || normalized === "PUT" || normalized === "PATCH" || normalized === "DELETE";
}

export function isCsrfRejectionDetail(detail: string | undefined): boolean {
  return detail?.trim() === CSRF_REJECTION;
}

export function shouldAttachCsrfHeader(method: string | undefined, isBrowser: boolean): boolean {
  return isBrowser && isUnsafeHttpMethod(method);
}