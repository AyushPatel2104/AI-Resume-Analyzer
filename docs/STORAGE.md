# Resume file storage

## Backends

| `STORAGE_BACKEND` | Use case |
|-------------------|----------|
| `local` (default) | Local development and automated tests. Files under `UPLOAD_DIR`. |
| `supabase` | Production durable storage in a **private** Supabase Storage bucket. |

Local development **does not** require Supabase credentials.

## Supabase project setup (manual — outside this repo)

1. Create a Supabase project (free tier).
2. Open **Storage** → create a **private** bucket (e.g. `resumes`).
3. Do **not** expose the bucket publicly.
4. Keep the **service role key** server-side only (Render/backend environment).

Optional hardening: storage policies that deny direct client access; the FastAPI backend uses the service role only on the server.

## Environment variables (names only)

Set on the **backend** host when `STORAGE_BACKEND=supabase`:

| Variable | Purpose |
|----------|---------|
| `STORAGE_BACKEND` | `supabase` |
| `SUPABASE_URL` | Project API URL (`https://<ref>.supabase.co`) |
| `SUPABASE_SERVICE_ROLE_KEY` | Server-only credential for Storage API |
| `SUPABASE_STORAGE_BUCKET` | Private bucket name |
| `SUPABASE_STORAGE_TIMEOUT_SECONDS` | HTTP timeout (optional) |

When `DEBUG=false` and `STORAGE_BACKEND=supabase`, startup validation **fails fast** if any required Supabase variable is missing.

Never set service-role values in `NEXT_PUBLIC_*` or the frontend.

## Object key layout

Server-generated only (never from the client):

```
{user_id}/{resume_id}/{file_uuid}_{sanitized_filename}
```

`resumes.stored_path` stores an opaque reference:

```
supabase:{bucket}/{object_key}
```

No public URLs are stored in the database.

## Upload flow

1. Authenticated `POST /api/v1/resumes` (unchanged auth).
2. Parse and validate file (size, extension) via existing parser rules.
3. Pre-generate `resume_id` (UUID).
4. Upload bytes to Supabase Storage under the user/resume namespace.
5. Insert DB row; on DB failure, delete the uploaded object (best-effort cleanup).

## Download flow

`GET /api/v1/resumes/{resume_id}/file` — requires JWT; ownership enforced via `get_owned_resume`. Bytes are streamed from local disk or fetched from Supabase using the service role (never returned to the client).

## Delete flow

`DELETE /api/v1/resumes/{resume_id}` — ownership is verified via `get_owned_resume` before any storage delete. The database row is removed **only after** stored-file deletion succeeds.

| Outcome | HTTP | Database | Stored file |
|---------|------|----------|-------------|
| Storage delete fails (network error, permission, mismatched bucket/key, etc.) | **503** `Could not delete stored resume file. Resume was not removed.` | Row **unchanged** | Still present |
| Storage delete succeeds, then database `commit` fails | **500** `Could not remove resume record after deleting stored file.` | Row **may remain** | Already deleted |
| Storage delete succeeds and commit succeeds | **204** | Row removed | Gone (or was already absent, 404 on Supabase) |

If you receive **500** after a successful storage delete, the resume may still appear in the library but the original file may be gone. **Retry** `DELETE /api/v1/resumes/{resume_id}` once the database issue is resolved; a missing object in storage is treated as success (idempotent delete).

Cross-user protection: Supabase read/delete skip keys that do not belong to the authenticated user’s namespace. Bucket names embedded in `stored_path` must match `SUPABASE_STORAGE_BUCKET`.

## Free-tier caveats

- Supabase free storage and egress quotas apply; monitor usage in the dashboard.
- Large models or extra binaries are not required for storage (uses existing `httpx`).
- Free tiers may pause or throttle; plan accordingly for portfolio uptime.

See also [PRODUCTION.md](PRODUCTION.md) for Render/Vercel deployment context.