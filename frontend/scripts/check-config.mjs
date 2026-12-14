// `pnpm check:config [--target production]`: runs the backend's offline config check, which validates both
// backend/.env and frontend/.env.local. Never prints values, never calls a provider, spends no quota.
import { spawnSync } from "node:child_process";
import { existsSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const backend = join(dirname(fileURLToPath(import.meta.url)), "..", "..", "backend");
const candidates = ["uv", process.env.APPDATA && join(process.env.APPDATA, "Python", "Python314", "Scripts", "uv.exe")].filter(Boolean);
const uv = candidates.find((c) => c === "uv" ? spawnSync("uv", ["--version"], { stdio: "ignore", shell: process.platform === "win32" }).status === 0 : existsSync(c));
if (!uv) {
  console.error("uv not found. Install it (https://docs.astral.sh/uv/) or run from backend/: uv run python scripts/check_config.py");
  process.exit(2);
}
const r = spawnSync(uv, ["run", "python", "scripts/check_config.py", ...process.argv.slice(2)], { cwd: backend, stdio: "inherit", shell: uv === "uv" && process.platform === "win32" });
process.exit(r.status ?? 1);
