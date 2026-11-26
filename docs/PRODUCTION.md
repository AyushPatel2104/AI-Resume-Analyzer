# Production deployment guide

Target stack (zero paid tier): **Vercel** (frontend), **Render Free** (backend), **PostgreSQL-compatible** managed DB (free tier). No paid APIs required for core features.

## Architecture

```
Browser → Vercel (Next.js) → HTTPS → Render (FastAPI) → PostgreSQL
                                              ↘ ephemeral local disk (NOT durable)
```

## A. Implemented in code

- `DATABASE_URL` drives SQLAlchemy + Alembic (SQLite for local dev/tests when `DEBUG=true`; PostgreSQL required when `DEBUG=false`).
- Production config validation: `DEBUG=false` requires PostgreSQL `DATABASE_URL` (SQLite rejected), `JWT_SECRET_KEY` (≥32 chars), and explicit `CORS_ORIGINS` (no `*`).
- PostgreSQL connection pool defaults: `DB_POOL_SIZE=2`, `DB_MAX_OVERFLOW=2` (SQLAlchemy; SQLite ignores pool sizing).
- Alembic-only schema changes; startup runs `alembic upgrade head`.
- Safe migration `002_applications`: skips create if table already exists (no auto-drop of data).
- Storage abstraction (`StorageProvider`) — `local` (dev) or `supabase` (durable private bucket). See [STORAGE.md](STORAGE.md).
- SSRF-hardened job URL import (existing Phase 4, regression tests).
- In-memory rate limits (configurable, single-instance limitation documented).
- Security headers, request IDs, safe 500 responses when `DEBUG=false`.
- `/health` (liveness) and `/health/ready` (DB check).
- OpenAPI/docs disabled when `DEBUG=false`.
- CSRF enforcement on cookie-authenticated unsafe API methods; fail-closed when `DEBUG=false` if disabled.
- CI (GitHub Actions): backend pytest + migration roundtrip; frontend lint, Vitest, TypeScript check, production build; isolated Playwright P0 on Chromium (see [E2E.md](E2E.md)).

## B. Requires deployment environment configuration

Set on **Render** (backend):

| Variable | Required | Notes |
|----------|----------|--------|
| `DATABASE_URL` | Yes | PostgreSQL only when `DEBUG=false`. Use your provider URL; do not use SQLite in production. |
| `DB_POOL_SIZE` | Optional | Default `2` (PostgreSQL / pooled backends) |
| `DB_MAX_OVERFLOW` | Optional | Default `2` |
| `JWT_SECRET_KEY` | Yes | Random ≥32 characters |
| `DEBUG` | Yes | `false` |
| `CSRF_ENFORCEMENT_ENABLED` | Yes | Must be `true` when `DEBUG=false` (startup validation rejects `false`). |
| `CORS_ORIGINS` | Yes | Comma-separated **exact** frontend origins (scheme + host + port). One entry per deployed URL you use — no `*`. Required for credentialed (`credentials: "include"`) browser calls and HttpOnly auth cookies. When you add custom subdomains, list each frontend origin explicitly (e.g. production app URL and any preview URLs you rely on). SameSite/cookie domain is configured separately via `AUTH_COOKIE_*` after domain topology is decided. |
| `PORT` | Auto | Render sets `PORT`; Dockerfile uses `${PORT}` |
| `STORAGE_BACKEND` | Yes | `supabase` recommended for durable resume files; `local` is ephemeral on Render |
| `SUPABASE_URL` | Yes (if supabase) | Project API URL |
| `SUPABASE_SERVICE_ROLE_KEY` | Yes (if supabase) | Server-only; never in frontend |
| `SUPABASE_STORAGE_BUCKET` | Yes (if supabase) | Private bucket name |
| `UPLOAD_DIR` | Optional | Local/`STORAGE_BACKEND=local` only |
| `RATE_LIMIT_*` | Optional | Tune per traffic |

Set on **Vercel** (frontend):

| Variable | Required | Notes |
|----------|----------|--------|
| `NEXT_PUBLIC_API_URL` | Yes | Public HTTPS URL of Render API (no secrets) |

Optional backend: `OPENAI_API_KEY` (Career Assistant polish only).

Optional local semantic matching: install `backend/requirements-semantic.txt` and set `SEMANTIC_MODEL_ENABLED=true` — see [SEMANTIC_MATCHING.md](SEMANTIC_MATCHING.md). Default production behavior uses TF-IDF only.

## C. Requires live verification

- End-to-end login, upload, analyze, applications on deployed URLs.
- PostgreSQL connectivity from Render to your DB host (SSL/firewall).
- Fresh production database: run `alembic upgrade head` once on empty PostgreSQL — never copy or overwrite local SQLite data.
- CORS preflight from Vercel origin to API (`Access-Control-Allow-Credentials: true`; origins must match `CORS_ORIGINS` exactly).
- Login from the browser: `Set-Cookie` on the API host and subsequent API calls with `credentials: "include"` (frontend B2b+).
- Confirm resume files after Render redeploy (local disk expectation).

## Storage limitation

`STORAGE_BACKEND=local` stores files on the container filesystem. **Render Free disk is not durable** — redeploys can delete uploads. The app logs a warning when `DEBUG=false` and local storage is used.

For production, set `STORAGE_BACKEND=supabase` and configure Supabase Storage (private bucket + server-side service role). Details: [STORAGE.md](STORAGE.md).

## Database backups

No automated backups are configured in this repository. You are responsible for provider backups/snapshots on your PostgreSQL service.

## Migrations

```bash
cd backend
alembic upgrade head
```

Application startup also runs migrations. Do not use `create_all()` in production.

Use a **new** PostgreSQL database for production. Local `./data/resume_analyzer.db` and uploads stay on your machine only.

## Supabase PostgreSQL connection modes

Copy the exact **host**, **username**, and **connection string** from **Supabase Dashboard → Connect**. Do not invent pooler hostnames or credentials in env files.

| Mode | Port | Notes |
|------|------|--------|
| **Shared Session pooler** (preferred for Render FastAPI) | **5432** | Long-lived workers; our initial production default |
| Shared Transaction pooler | **6543** | Transaction-pooling mode; optional, not the default for this app |
| Direct connection | **5432** | Bypasses pooler; IPv4/IPv6 reachability depends on your host (use Dashboard guidance) |

Use `postgresql+psycopg2://` in `DATABASE_URL` if your copied string uses `postgresql://` — add the `+psycopg2` driver prefix.

- Keep SSL query params from the Dashboard string (e.g. `sslmode=require`); the app passes `DATABASE_URL` through unchanged.
- Pool tuning on Render free tier: `DB_POOL_SIZE=2`, `DB_MAX_OVERFLOW=2`.

## Health checks

- **Liveness:** `GET /health` → `{"status":"ok"}`
- **Readiness:** `GET /health/ready` → includes database probe
- Legacy: `GET /api/v1/health`

Configure Render **readiness** to `GET /health/ready` (database `SELECT 1`). Use `GET /health` only for liveness (process up, no DB probe).

**Docker image `HEALTHCHECK`:** uses `GET /health` (liveness) so a container can stay healthy when you run SQLite locally (`DEBUG=true`) without a Postgres sidecar. The bundled `docker-compose.yml` stack still uses Postgres; readiness is available at `/health/ready` for manual checks or platform config on hosts that expose the API.

For local browser smoke tests see [E2E.md](E2E.md). **Never** point Playwright at production.

## Browser authentication (cookie-only, B2d)

The **browser UI** authenticates exclusively with the backend **HttpOnly** session cookie. The frontend does **not** store JWTs in `localStorage`, `sessionStorage`, or a JavaScript-readable cookie, and does **not** send `Authorization: Bearer` on browser API calls.

| Concern | Behavior |
|---------|----------|
| Login / register | `credentials: "include"`; backend sets HttpOnly cookie on the **API host**; CSRF token captured from `X-CSRF-Token` response header (or refreshed via `GET /api/v1/auth/csrf`). |
| Authenticated reads | `GET` with `credentials: "include"` only — no CSRF header. |
| Unsafe methods | `POST` / `PUT` / `PATCH` / `DELETE` require in-memory CSRF + `credentials: "include"`. Missing CSRF triggers coordinated refresh via `GET /api/v1/auth/csrf`; failed refresh **blocks** the request. |
| Logout | Cookie + CSRF; up to **one** retry after CSRF refresh (`idempotent` logout only). |
| Dashboard gate | Client-side `GET /api/v1/auth/me` (cookie) — Next.js middleware **cannot** read the API-host HttpOnly cookie on a separate frontend origin. |
| SSR data | Dashboard lists/details load in **client components** with credentialed `fetch` so cookies stay in the browser. |

### Credentialed CORS

- Backend `CORS_ORIGINS` must list every **exact** frontend origin (scheme + host + port).
- Browser calls use `credentials: "include"`; responses must include `Access-Control-Allow-Credentials: true` and a matching `Access-Control-Allow-Origin` (never `*`).

### Cookie attributes (backend `AUTH_COOKIE_*`)

| Deployment | Typical settings |
|------------|------------------|
| **Local** (`DEBUG=true`, same machine) | `AUTH_COOKIE_HTTPONLY=true`, `SameSite=lax`, `Secure=false` acceptable on `http://localhost`. Frontend `NEXT_PUBLIC_API_URL` must match a listed CORS origin (e.g. `http://localhost:3000` → API `http://localhost:8000`). |
| **Same-site production** (app + API under related hosts where cookies can be scoped) | `HttpOnly`, `Secure=true`, `SameSite=lax` or `strict` if all navigation stays same-site. |
| **Cross-site production** (e.g. Vercel frontend + Render API on different registrable domains) | `HttpOnly`, `Secure=true`, **`SameSite=None`** (required for cross-site credentialed XHR/fetch). Set `AUTH_COOKIE_DOMAIN` only when you intentionally scope a parent domain; do not use wildcards. |

Do not weaken `HttpOnly`, CSRF enforcement, or Origin/Referer checks to simplify hosting.

### Bearer tokens (backend)

The API may still accept `Authorization: Bearer` for **non-browser** clients (scripts, mobile, API tools). When an auth **cookie is present**, CSRF + origin checks still apply — Bearer does not bypass CSRF.

### SSR / middleware limitation

The session cookie is bound to the **API origin**. Next.js server components and edge middleware on the **frontend origin** do not receive that cookie during RSC render. Protected routes rely on client bootstrap (`/auth/me`) rather than duplicating the JWT into a frontend-readable cookie.

## Rate limiting

In-process token bucket per client IP and route group. Returns **429** when exceeded. Not shared across multiple instances — document if you scale horizontally.

## Security checklist

- [ ] `DEBUG=false`
- [ ] `CSRF_ENFORCEMENT_ENABLED=true` (required when `DEBUG=false`; see `backend/app/config.py`)
- [ ] Strong `JWT_SECRET_KEY` (≥32 characters)
- [ ] `AUTH_COOKIE_HTTPONLY=true` (required when `DEBUG=false`)
- [ ] `AUTH_COOKIE_SECURE=true` (required when `DEBUG=false`; use HTTPS on the API host)
- [ ] `AUTH_COOKIE_SAMESITE=none` when frontend and API are **cross-site** (e.g. Vercel + Render on different registrable domains); `lax` or `strict` only if the browser treats app + API as same-site
- [ ] Exact `CORS_ORIGINS` for every deployed frontend origin (production + any preview URLs you use); no `*`
- [ ] Credentialed CORS verified in the browser (`credentials: "include"`, `Access-Control-Allow-Credentials: true`, matching `Access-Control-Allow-Origin`)
- [ ] Browser session via HttpOnly API cookie only — no JWT in `NEXT_PUBLIC_*` or frontend storage
- [ ] No secrets in `NEXT_PUBLIC_*`
- [ ] PostgreSQL credentials only in `DATABASE_URL` on the backend host
- [ ] `STORAGE_BACKEND=supabase` with **private** bucket; `SUPABASE_SERVICE_ROLE_KEY` server-only on Render (never Vercel, never frontend)
- [ ] Run `alembic upgrade head` on a **new** production database before traffic

## CI

On **push** and **pull_request** to `main` / `master`, [`.github/workflows/ci.yml`](../.github/workflows/ci.yml) runs three jobs (no repository secrets required):

| Job | Working directory | Steps |
|-----|-------------------|--------|
| `backend` | `backend/` | `pip install -r requirements.txt` → `pytest -q` (isolated SQLite via test harness) → `pytest tests/test_migrations.py -q` |
| `frontend` | `frontend/` | `npm ci` → `npm run lint` → `npm run test` (Vitest) → `npm run typecheck` → `npm run build` |
| `frontend-e2e` | `frontend/` (+ backend pip for API) | `npm ci` → `npx playwright install --with-deps chromium` → `npm run e2e` with isolated `data/e2e/` stack (`localhost:3010` / `:8010`); uploads `playwright-report/` on failure |

Local equivalents: `cd backend && python -m pytest -q`; `cd frontend && npm run lint && npm run test && npm run typecheck && npm run build`; `cd frontend && npm run e2e` (see [E2E.md](E2E.md)).

**Not in CI:** live Supabase/PostgreSQL connectivity, cross-site staging cookie behavior, or production URLs — those belong in staging verification (§C above).
