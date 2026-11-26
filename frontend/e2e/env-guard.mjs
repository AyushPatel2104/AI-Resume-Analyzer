import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
export const REPO_ROOT = path.resolve(__dirname, "../..");
export const E2E_DATA_ROOT = path.join(REPO_ROOT, "data", "e2e");
export const E2E_DB_FILE = path.join(E2E_DATA_ROOT, "playwright.db");
export const E2E_UPLOAD_DIR = path.join(E2E_DATA_ROOT, "uploads");

const BLOCKED_DB_FRAGMENTS = [
  "resume_analyzer.db",
  "postgresql",
  "postgres://",
  "supabase",
];

export function assertE2eIsolation(env = process.env) {
  const dbUrl = env.DATABASE_URL ?? "";
  const uploadDir = path.resolve(env.UPLOAD_DIR ?? E2E_UPLOAD_DIR);

  const normalizedUpload = uploadDir.replace(/\\/g, "/").toLowerCase();
  if (!normalizedUpload.includes("/data/e2e/") && !normalizedUpload.endsWith("/data/e2e/uploads")) {
    throw new Error(`E2E refused: UPLOAD_DIR must live under data/e2e. Got: ${uploadDir}`);
  }

  const normalizedDb = dbUrl.toLowerCase();
  for (const fragment of BLOCKED_DB_FRAGMENTS) {
    if (normalizedDb.includes(fragment)) {
      throw new Error(`E2E refused: DATABASE_URL looks non-isolated (${fragment}).`);
    }
  }

  if (!normalizedDb.includes("e2e") && !dbUrl.includes("playwright.db")) {
    throw new Error(`E2E refused: DATABASE_URL must use dedicated E2E SQLite (playwright.db under data/e2e).`);
  }

  if (env.SUPABASE_URL?.trim() || env.SUPABASE_SERVICE_ROLE_KEY?.trim()) {
    throw new Error("E2E refused: Supabase credentials must not be set for Playwright runs.");
  }
}

export function buildE2eBackendEnv() {
  fs.mkdirSync(E2E_UPLOAD_DIR, { recursive: true });

  const dbPath = E2E_DB_FILE.replace(/\\/g, "/");
  const databaseUrl = `sqlite:///${dbPath}`;
  const uploadDir = E2E_UPLOAD_DIR;

  const env = {
    ...process.env,
    DEBUG: "true",
    JWT_SECRET_KEY: process.env.JWT_SECRET_KEY ?? "test-jwt-secret-key-at-least-32-chars!!",
    RATE_LIMIT_ENABLED: "false",
    STORAGE_BACKEND: "local",
    DATABASE_URL: databaseUrl,
    UPLOAD_DIR: uploadDir,
    CORS_ORIGINS:
      process.env.E2E_CORS_ORIGINS ??
      "http://localhost:3000,http://127.0.0.1:3000,http://localhost:3010,http://127.0.0.1:3010",
    SUPABASE_URL: "",
    SUPABASE_SERVICE_ROLE_KEY: "",
    SUPABASE_STORAGE_BUCKET: "",
    CSRF_ENFORCEMENT_ENABLED: "true",
  };

  assertE2eIsolation(env);
  return env;
}

export function resetE2eStorage() {
  fs.mkdirSync(E2E_UPLOAD_DIR, { recursive: true });
  if (fs.existsSync(E2E_DB_FILE)) {
    fs.unlinkSync(E2E_DB_FILE);
  }
  for (const entry of fs.readdirSync(E2E_UPLOAD_DIR)) {
    fs.rmSync(path.join(E2E_UPLOAD_DIR, entry), { recursive: true, force: true });
  }
}