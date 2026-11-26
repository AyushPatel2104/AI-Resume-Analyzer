import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const repoRoot = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "../..");
const uploadDir = path.join(repoRoot, "data", "e2e", "uploads");

/** Ensures E2E data dirs exist; DB reset runs in start-backend.mjs before uvicorn. */
export default async function globalSetup() {
  fs.mkdirSync(uploadDir, { recursive: true });
}