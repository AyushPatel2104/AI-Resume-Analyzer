# Browser E2E testing (Playwright)

End-to-end smoke tests exercise the real Next.js UI against a **local** FastAPI backend with an **isolated** SQLite database and upload directory.

## Requirements

- Node.js 20+
- Python 3.11+ with backend dependencies (`pip install -r backend/requirements.txt`)
- Chromium via Playwright (install once):

```bash
cd frontend
npm ci
npm install   # if you added @playwright/test locally
npx playwright install chromium
```

On Linux CI, system deps: `npx playwright install --with-deps chromium`.

## Isolation (mandatory)

| Resource | Location |
|----------|----------|
| SQLite DB | `data/e2e/playwright.db` |
| Uploads | `data/e2e/uploads/` |
| Users | `e2e-<id>@example.com` (disposable; isolated DB only) |

The E2E backend starter (`frontend/e2e/start-backend.mjs`) **refuses** to run if:

- `DATABASE_URL` looks like production PostgreSQL or `resume_analyzer.db`
- `UPLOAD_DIR` is outside `data/e2e/`
- Supabase credentials are set

**Never** point E2E at production, Render, Vercel, or live Supabase. **Do not** use your normal `backend/data/` database.

## Run P0 smoke locally

```bash
cd frontend
npm run e2e
```

Headed mode:

```bash
npm run e2e:headed
```

HTML report after a run:

```bash
npm run e2e:report
```

Environment overrides (local only):

| Variable | Default |
|----------|---------|
| `PLAYWRIGHT_BASE_URL` | `http://localhost:3010` |
| `E2E_FRONTEND_PORT` | `3010` |
| `E2E_BACKEND_PORT` | `8010` |
| `E2E_API_ORIGIN` | `http://localhost:8010` |
| `PLAYWRIGHT_ALLOW_REMOTE` | unset (required for non-local base URL) |

Dedicated **3010/8010** avoids clashing with a local dev stack on 3000/8000. Playwright always starts a fresh `node e2e/start-backend.mjs` and `npm run dev -- --port <E2E_FRONTEND_PORT>` (`reuseExistingServer: false`). Use **`localhost`** for the UI (not `127.0.0.1`) so Next.js dev client bundles hydrate correctly.

## P0 suite (9 tests)

Serial smoke flow: health → register → dashboard → resume upload → job → analyze → logout → unauthenticated dashboard → safe `next` redirect.

Fixture: `frontend/e2e/fixtures/e2e-resume.pdf` (synthetic PDF, no real PII).

## Vitest vs Playwright

- **Vitest** (`npm run test`): mocked fetch, no browser.
- **Playwright** (`npm run e2e`): real Chromium, real cookies/CSRF.

## CI

GitHub Actions job `frontend-e2e` installs Chromium, runs the P0 suite with a fresh `data/e2e/` tree. Artifacts: `playwright-report/` on failure.

## Cookie testing scope

Localhost tests verify HttpOnly cookies, no token in `localStorage` or `document.cookie`, and `SameSite=Lax` for credentialed requests between `localhost:3010` and `:8010`. **Cross-site** production cookie behavior (`SameSite=None; Secure`) requires a dedicated staging environment — not covered by this suite.