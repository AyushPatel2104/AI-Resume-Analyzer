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
- CI: backend tests + migration test; frontend lint + build.

## B. Requires deployment environment configuration

Set on **Render** (backend):

| Variable | Required | Notes |
|----------|----------|--------|
| `DATABASE_URL` | Yes | PostgreSQL only when `DEBUG=false`. Use your provider URL; do not use SQLite in production. |
| `DB_POOL_SIZE` | Optional | Default `2` (PostgreSQL / pooled backends) |
| `DB_MAX_OVERFLOW` | Optional | Default `2` |
| `JWT_SECRET_KEY` | Yes | Random ≥32 characters |
| `DEBUG` | Yes | `false` |
| `CORS_ORIGINS` | Yes | Comma-separated Vercel preview/production URLs |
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

## C. Requires live verification

- End-to-end login, upload, analyze, applications on deployed URLs.
- PostgreSQL connectivity from Render to your DB host (SSL/firewall).
- Fresh production database: run `alembic upgrade head` once on empty PostgreSQL — never copy or overwrite local SQLite data.
- CORS preflight from Vercel origin to API.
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

## Rate limiting

In-process token bucket per client IP and route group. Returns **429** when exceeded. Not shared across multiple instances — document if you scale horizontally.

## Security checklist

- [ ] `DEBUG=false`
- [ ] Strong `JWT_SECRET_KEY`
- [ ] Explicit `CORS_ORIGINS` (your Vercel URLs only)
- [ ] No secrets in `NEXT_PUBLIC_*`
- [ ] PostgreSQL credentials only in `DATABASE_URL` on host
- [ ] `STORAGE_BACKEND=supabase` with private bucket and service role only on Render

## CI

GitHub Actions workflow `.github/workflows/ci.yml` runs tests and frontend build on push/PR (no secrets required).
