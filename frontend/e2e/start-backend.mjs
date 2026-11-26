import { spawn } from "node:child_process";
import path from "node:path";

import { REPO_ROOT, buildE2eBackendEnv, resetE2eStorage } from "./env-guard.mjs";

const backendDir = path.join(REPO_ROOT, "backend");
resetE2eStorage();
const port = process.env.E2E_BACKEND_PORT ?? "8010";
const env = { ...buildE2eBackendEnv(), E2E_BACKEND_PORT: port };

const python = process.env.E2E_PYTHON ?? (process.platform === "win32" ? "python" : "python3");

const child = spawn(
  python,
  ["-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", port],
  {
    cwd: backendDir,
    env,
    stdio: "inherit",
    shell: process.platform === "win32",
  },
);

child.on("exit", (code) => process.exit(code ?? 1));