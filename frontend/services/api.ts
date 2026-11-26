import type {
  AnalysisDetail,
  AnalysisSummary,
  AnalyzeResponse,
  ApiError,
  ApplicationDetail,
  ApplicationListResponse,
  AuthTokenResponse,
  CareerAskResponse,
  CareerReviewResponse,
  JobDetail,
  JobImportPreview,
  JobSummary,
  ChangePasswordRequest,
  DeleteAccountRequest,
  LoginRequest,
  RegisterRequest,
  UserProfileUpdateRequest,
  ResumeDetail,
  ResumeIntelligenceResponse,
  ResumeSummary,
  RewriteResponse,
  UserPublic,
} from "@/types/api";
import {
  clearAuthSession,
  hasAuthSessionHint,
  markAuthSessionActive,
  purgeLegacyClientTokens,
} from "@/services/auth-session";
import {
  handleAuthenticatedSessionExpired,
  resetSessionRecoveryState,
} from "@/services/session-recovery";
import {
  CSRF_RESPONSE_HEADER,
  captureCsrfFromResponse,
  getCsrfToken,
  isCsrfRejectionDetail,
  shouldAttachCsrfHeader,
} from "@/services/csrf-token";

const API_BASE = (process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000").replace(/\/$/, "");
const API_PREFIX = "/api/v1";

/** Cross-origin HttpOnly session cookie authenticates browser requests (B2d). */
const API_CREDENTIALS: RequestCredentials = "include";

let csrfRefreshInFlight: Promise<boolean> | null = null;

const isBrowser = (): boolean => typeof window !== "undefined";

function apiUrl(path: string): string {
  return `${API_BASE}${API_PREFIX}${path}`;
}

export class SessionSecurityError extends Error {
  constructor(message = "Session security check failed. Please refresh the page or sign in again.") {
    super(message);
    this.name = "SessionSecurityError";
  }
}

async function parseError(response: Response): Promise<string> {
  try {
    const body = (await response.json()) as ApiError;
    if (typeof body.detail === "string") return body.detail;
  } catch {
    /* ignore */
  }
  return `Request failed (${response.status})`;
}

async function parseErrorDetail(response: Response): Promise<string> {
  const clone = response.clone();
  return parseError(clone);
}

export type AuthFetchOptions = {
  /** Allow one CSRF refresh + retry (logout only) */
  idempotent?: boolean;
  skipCsrfRetry?: boolean;
  /** Skip centralized 401 session recovery (logout error path). */
  skipSessionExpiryHandling?: boolean;
};

/** Paths that must not run session-expiry recovery on 401. */
const SESSION_EXPIRY_EXCLUDED_PATHS = new Set(["/auth/logout"]);

function shouldHandleAuthenticatedSessionExpiry(path: string, options: AuthFetchOptions): boolean {
  if (!isBrowser()) return false;
  if (options.skipSessionExpiryHandling) return false;
  if (SESSION_EXPIRY_EXCLUDED_PATHS.has(path)) return false;
  return true;
}

/**
 * Refresh CSRF header using the credentialed session cookie (browser only).
 */
export async function refreshCsrfToken(): Promise<boolean> {
  if (!isBrowser()) return false;
  if (csrfRefreshInFlight) return csrfRefreshInFlight;
  csrfRefreshInFlight = (async () => {
    const response = await fetch(apiUrl("/auth/csrf"), {
      method: "GET",
      credentials: API_CREDENTIALS,
      cache: "no-store",
    });
    if (response.status === 401) {
      handleAuthenticatedSessionExpired();
      return false;
    }
    if (!response.ok) return false;
    return captureCsrfFromResponse(response);
  })().finally(() => {
    csrfRefreshInFlight = null;
  });
  return csrfRefreshInFlight;
}

/** Ensure a CSRF token exists before cookie-authenticated unsafe requests. */
export async function ensureCsrfToken(): Promise<void> {
  if (!isBrowser()) return;
  if (getCsrfToken()) return;
  const ok = await refreshCsrfToken();
  if (!ok) {
    throw new SessionSecurityError("Could not prepare a secure session. Try signing in again.");
  }
}

async function establishSessionFromAuthResponse(response: Response): Promise<void> {
  markAuthSessionActive();
  resetSessionRecoveryState();
  purgeLegacyClientTokens();
  const captured = captureCsrfFromResponse(response);
  if (!captured) {
    const refreshed = await refreshCsrfToken();
    if (!refreshed) {
      clearAuthSession();
      throw new SessionSecurityError("Signed in, but secure session setup failed. Please try again.");
    }
  }
}

/**
 * Verifies the HttpOnly cookie session and restores CSRF (browser dashboard bootstrap).
 */
export async function bootstrapClientSession(): Promise<boolean> {
  if (!isBrowser()) return false;
  purgeLegacyClientTokens();
  try {
    await fetchCurrentUser();
    markAuthSessionActive();
    resetSessionRecoveryState();
    if (!getCsrfToken()) {
      await ensureCsrfToken();
    }
    return true;
  } catch {
    clearAuthSession();
    return false;
  }
}

async function authFetch(
  path: string,
  init: RequestInit = {},
  options: AuthFetchOptions = {},
): Promise<Response> {
  const method = init.method ?? "GET";
  const headers = new Headers(init.headers);

  if (shouldAttachCsrfHeader(method, isBrowser())) {
    await ensureCsrfToken();
    const csrf = getCsrfToken();
    if (!csrf) {
      throw new SessionSecurityError("Could not prepare a secure session. Try signing in again.");
    }
    headers.set(CSRF_RESPONSE_HEADER, csrf);
    if (init.body instanceof FormData) {
      headers.delete("Content-Type");
    }
  }

  const response = await fetch(apiUrl(path), { ...init, headers, credentials: API_CREDENTIALS });

  if (response.status === 401 && shouldHandleAuthenticatedSessionExpiry(path, options)) {
    handleAuthenticatedSessionExpired();
  }

  if (
    isBrowser() &&
    shouldAttachCsrfHeader(method, true) &&
    response.status === 403 &&
    !options.skipCsrfRetry
  ) {
    const detail = await parseErrorDetail(response);
    if (isCsrfRejectionDetail(detail)) {
      if (options.idempotent && (await refreshCsrfToken())) {
        return authFetch(path, init, { ...options, skipCsrfRetry: true });
      }
      throw new SessionSecurityError(
        options.idempotent
          ? "Session security check failed. Please refresh the page."
          : "This action was blocked for security. Refresh the page, then try again.",
      );
    }
  }

  return response;
}

export async function registerUser(payload: RegisterRequest): Promise<AuthTokenResponse> {
  const response = await fetch(apiUrl("/auth/register"), {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
    credentials: API_CREDENTIALS,
  });
  if (!response.ok) {
    throw new Error(await parseError(response));
  }
  const data = (await response.json()) as AuthTokenResponse;
  await establishSessionFromAuthResponse(response);
  return data;
}

export async function loginUser(payload: LoginRequest): Promise<AuthTokenResponse> {
  const response = await fetch(apiUrl("/auth/login"), {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
    credentials: API_CREDENTIALS,
  });
  if (!response.ok) {
    throw new Error(await parseError(response));
  }
  const data = (await response.json()) as AuthTokenResponse;
  await establishSessionFromAuthResponse(response);
  return data;
}

export async function logoutUser(): Promise<void> {
  const response = await authFetch(
    "/auth/logout",
    { method: "POST" },
    { idempotent: true, skipSessionExpiryHandling: true },
  );
  if (!response.ok) {
    throw new SessionSecurityError("Could not sign out securely. Refresh the page and try again.");
  }
  clearAuthSession();
}

export async function fetchCurrentUser(): Promise<UserPublic> {
  const response = await authFetch("/auth/me", { cache: "no-store" });
  if (!response.ok) {
    throw new Error(await parseError(response));
  }
  return (await response.json()) as UserPublic;
}

export async function updateUserProfile(payload: UserProfileUpdateRequest): Promise<UserPublic> {
  const response = await authFetch("/auth/me", {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  if (!response.ok) {
    throw new Error(await parseError(response));
  }
  return (await response.json()) as UserPublic;
}

export async function changePassword(payload: ChangePasswordRequest): Promise<void> {
  const response = await authFetch("/auth/change-password", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  if (!response.ok) {
    throw new Error(await parseError(response));
  }
  await establishSessionFromAuthResponse(response);
}

export async function deleteAccount(payload: DeleteAccountRequest): Promise<void> {
  const response = await authFetch("/auth/account", {
    method: "DELETE",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  if (!response.ok) {
    throw new Error(await parseError(response));
  }
  clearAuthSession();
}

export async function analyzeWithResumeAndJob(resumeId: string, jobId: string): Promise<AnalyzeResponse> {
  const form = new FormData();
  form.append("resume_id", resumeId);
  form.append("job_id", jobId);

  const response = await authFetch("/analyze", {
    method: "POST",
    body: form,
  });

  if (!response.ok) {
    throw new Error(await parseError(response));
  }

  return (await response.json()) as AnalyzeResponse;
}

/** Legacy fallback: creates a new saved job from pasted description. */
export async function analyzeWithResumeId(resumeId: string, jobDescription: string): Promise<AnalyzeResponse> {
  const form = new FormData();
  form.append("resume_id", resumeId);
  form.append("job_description", jobDescription);

  const response = await authFetch("/analyze", {
    method: "POST",
    body: form,
  });

  if (!response.ok) {
    throw new Error(await parseError(response));
  }

  return (await response.json()) as AnalyzeResponse;
}

/** Saves upload to library and runs analysis (legacy one-step flow). */
export async function analyzeResume(file: File, jobDescription: string): Promise<AnalyzeResponse> {
  const form = new FormData();
  form.append("resume", file);
  form.append("job_description", jobDescription);

  const response = await authFetch("/analyze", {
    method: "POST",
    body: form,
  });

  if (!response.ok) {
    throw new Error(await parseError(response));
  }

  return (await response.json()) as AnalyzeResponse;
}

export async function fetchResumes(): Promise<ResumeSummary[]> {
  const response = await authFetch("/resumes", { cache: "no-store" });
  if (!response.ok) {
    throw new Error(await parseError(response));
  }
  return (await response.json()) as ResumeSummary[];
}

export async function fetchResumeById(id: string): Promise<ResumeDetail> {
  const response = await authFetch(`/resumes/${id}`, { cache: "no-store" });
  if (!response.ok) {
    throw new Error(await parseError(response));
  }
  return (await response.json()) as ResumeDetail;
}

async function postCareer<T>(path: string, body: Record<string, unknown>): Promise<T> {
  const response = await authFetch(`/career-assistant/${path}`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  if (!response.ok) {
    throw new Error(await parseError(response));
  }
  return (await response.json()) as T;
}

export async function careerReview(resumeId: string, jobId?: string): Promise<CareerReviewResponse> {
  return postCareer("review", { resume_id: resumeId, job_id: jobId ?? null });
}

export async function careerRewriteSummary(resumeId: string, jobId?: string): Promise<RewriteResponse> {
  return postCareer("rewrite-summary", { resume_id: resumeId, job_id: jobId ?? null });
}

export async function careerRewriteBullet(
  resumeId: string,
  selectedText: string,
  jobId?: string,
): Promise<RewriteResponse> {
  return postCareer("rewrite-bullet", { resume_id: resumeId, job_id: jobId ?? null, selected_text: selectedText });
}

export async function careerRewriteProject(
  resumeId: string,
  selectedText: string,
  jobId?: string,
): Promise<RewriteResponse> {
  return postCareer("rewrite-project", { resume_id: resumeId, job_id: jobId ?? null, selected_text: selectedText });
}

export async function careerSkills(resumeId: string, jobId?: string): Promise<RewriteResponse> {
  return postCareer("skills", { resume_id: resumeId, job_id: jobId ?? null });
}

export async function careerAsk(resumeId: string, message: string, jobId?: string): Promise<CareerAskResponse> {
  return postCareer("ask", { resume_id: resumeId, job_id: jobId ?? null, message });
}

export async function fetchApplications(params?: {
  status?: string;
  job_id?: string;
  resume_id?: string;
  search?: string;
  sort?: string;
}): Promise<ApplicationListResponse> {
  const query = new URLSearchParams();
  if (params?.status) query.set("status", params.status);
  if (params?.job_id) query.set("job_id", params.job_id);
  if (params?.resume_id) query.set("resume_id", params.resume_id);
  if (params?.search) query.set("search", params.search);
  if (params?.sort) query.set("sort", params.sort);
  const qs = query.toString();
  const response = await authFetch(`/applications${qs ? `?${qs}` : ""}`, { cache: "no-store" });
  if (!response.ok) throw new Error(await parseError(response));
  return (await response.json()) as ApplicationListResponse;
}

export async function fetchApplicationById(id: string): Promise<ApplicationDetail> {
  const response = await authFetch(`/applications/${id}`, { cache: "no-store" });
  if (!response.ok) throw new Error(await parseError(response));
  return (await response.json()) as ApplicationDetail;
}

export async function createApplication(payload: {
  job_id: string;
  resume_id: string;
  status?: string;
  applied_at?: string;
  follow_up_date?: string;
  notes?: string;
  source?: string;
}): Promise<ApplicationDetail> {
  const response = await authFetch("/applications", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  if (!response.ok) throw new Error(await parseError(response));
  return (await response.json()) as ApplicationDetail;
}

export async function updateApplication(
  id: string,
  payload: Partial<{
    status: string;
    applied_at: string | null;
    follow_up_date: string | null;
    clear_follow_up_date: boolean;
    notes: string | null;
    source: string | null;
    clear_source: boolean;
  }>,
): Promise<ApplicationDetail> {
  const response = await authFetch(`/applications/${id}`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  if (!response.ok) throw new Error(await parseError(response));
  return (await response.json()) as ApplicationDetail;
}

export async function deleteApplication(id: string): Promise<void> {
  const response = await authFetch(`/applications/${id}`, { method: "DELETE" });
  if (!response.ok) throw new Error(await parseError(response));
}

export async function fetchResumeIntelligence(
  resumeId: string,
  jobId?: string,
): Promise<ResumeIntelligenceResponse> {
  const query = jobId ? `?job_id=${encodeURIComponent(jobId)}` : "";
  const response = await authFetch(`/resumes/${resumeId}/intelligence${query}`, { cache: "no-store" });
  if (!response.ok) {
    throw new Error(await parseError(response));
  }
  return (await response.json()) as ResumeIntelligenceResponse;
}

export async function uploadResume(file: File, name?: string): Promise<ResumeDetail> {
  const form = new FormData();
  form.append("resume", file);
  if (name?.trim()) {
    form.append("name", name.trim());
  }
  const response = await authFetch("/resumes", { method: "POST", body: form });
  if (!response.ok) {
    throw new Error(await parseError(response));
  }
  return (await response.json()) as ResumeDetail;
}

export async function renameResume(id: string, name: string): Promise<ResumeDetail> {
  const response = await authFetch(`/resumes/${id}`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ name }),
  });
  if (!response.ok) {
    throw new Error(await parseError(response));
  }
  return (await response.json()) as ResumeDetail;
}

export async function downloadResumeFile(
  resumeId: string,
  fallbackFilename: string,
  fileType?: string,
): Promise<void> {
  if (typeof window === "undefined") {
    throw new Error("Download is only available in the browser.");
  }
  const { parseContentDispositionFilename, sanitizeDownloadFilename, triggerBrowserDownload } = await import(
    "@/lib/download-filename"
  );
  const response = await authFetch(`/resumes/${resumeId}/file`, { cache: "no-store" });
  if (response.status === 401) {
    throw new Error("Sign in to download this resume.");
  }
  if (response.status === 404) {
    throw new Error("Original file not available.");
  }
  if (!response.ok) {
    throw new Error(await parseError(response));
  }
  const blob = await response.blob();
  const fromHeader = parseContentDispositionFilename(response.headers.get("Content-Disposition"));
  const filename = sanitizeDownloadFilename(fromHeader ?? fallbackFilename, fileType);
  triggerBrowserDownload(blob, filename);
}

export async function deleteResume(id: string): Promise<void> {
  const response = await authFetch(`/resumes/${id}`, { method: "DELETE" });
  if (!response.ok) {
    throw new Error(await parseError(response));
  }
}

export async function fetchJobs(): Promise<JobSummary[]> {
  const response = await authFetch("/jobs", { cache: "no-store" });
  if (!response.ok) {
    throw new Error(await parseError(response));
  }
  return (await response.json()) as JobSummary[];
}

export async function fetchJobById(id: string): Promise<JobDetail> {
  const response = await authFetch(`/jobs/${id}`, { cache: "no-store" });
  if (!response.ok) {
    throw new Error(await parseError(response));
  }
  return (await response.json()) as JobDetail;
}

export async function previewJobImport(url: string): Promise<JobImportPreview> {
  const response = await authFetch("/jobs/import/preview", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ url }),
  });
  if (!response.ok) {
    throw new Error(await parseError(response));
  }
  return (await response.json()) as JobImportPreview;
}

export async function createJob(payload: {
  title: string;
  company_name?: string | null;
  job_description: string;
  source_url?: string | null;
}): Promise<JobDetail> {
  const response = await authFetch("/jobs", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  if (!response.ok) {
    throw new Error(await parseError(response));
  }
  return (await response.json()) as JobDetail;
}

export async function updateJob(
  id: string,
  payload: Partial<{ title: string; company_name: string | null; job_description: string; source_url: string | null }>,
): Promise<JobDetail> {
  const response = await authFetch(`/jobs/${id}`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  if (!response.ok) {
    throw new Error(await parseError(response));
  }
  return (await response.json()) as JobDetail;
}

export async function deleteJob(id: string): Promise<void> {
  const response = await authFetch(`/jobs/${id}`, { method: "DELETE" });
  if (!response.ok) {
    throw new Error(await parseError(response));
  }
}

export async function fetchAnalysisHistory(limit = 10): Promise<AnalysisSummary[]> {
  const response = await authFetch(`/analyze/history?limit=${limit}`, { cache: "no-store" });
  if (!response.ok) {
    throw new Error(await parseError(response));
  }
  return (await response.json()) as AnalysisSummary[];
}

export async function fetchAnalysisById(id: string): Promise<AnalysisDetail> {
  const response = await authFetch(`/analyze/${id}`, { cache: "no-store" });
  if (!response.ok) {
    throw new Error(await parseError(response));
  }
  return (await response.json()) as AnalysisDetail;
}

export async function checkApiHealth(): Promise<boolean> {
  try {
    const response = await fetch(apiUrl("/health"), { cache: "no-store" });
    return response.ok;
  } catch {
    return false;
  }
}

export function hasClientSession(): boolean {
  return hasAuthSessionHint();
}