import { execFile } from "node:child_process";
import { existsSync } from "node:fs";
import { mkdtemp, readFile, rm, writeFile } from "node:fs/promises";
import { tmpdir } from "node:os";
import path from "node:path";

function executable() {
  const explicit = process.env.GOOD_TRADER_CODEX_BIN;
  if (explicit) {
    if (path.isAbsolute(explicit) && existsSync(explicit) && (process.platform !== "win32" || /\.exe$/i.test(explicit))) return explicit;
    throw new Error("GOOD_TRADER_CODEX_BIN 需要有效的原生執行檔完整路徑");
  }
  if (process.platform !== "win32") return "codex";

  const dirs = (process.env.PATH || "").split(path.delimiter).filter(path.isAbsolute);
  if (process.env.APPDATA) dirs.push(path.join(process.env.APPDATA, "npm"));
  const target = (process.arch === "arm64" ? "aarch64" : "x86_64") + "-pc-windows-msvc";
  const platformPackage = "@openai/codex-win32-" + process.arch;
  for (const dir of dirs) {
    const npm = path.join(dir, "node_modules");
    const candidates = [
      path.join(dir, "codex.exe"),
      ...[path.join(npm, "@openai/codex/node_modules"), npm].map(modules =>
        path.join(modules, platformPackage, "vendor", target, "bin/codex.exe"))
    ];
    const match = candidates.find(existsSync);
    if (match) return match;
  }
  throw new Error("找不到 Codex CLI，請安裝或設定 GOOD_TRADER_CODEX_BIN");
}

function run(command, args, options, input = "") {
  return new Promise((resolve, reject) => {
    const child = execFile(command, args, { windowsHide: true, timeout: 60000, maxBuffer: 1024 * 1024, ...options }, (error, stdout, stderr) => {
      if (!error) return resolve(stdout);
      if (error.killed) return reject(new Error("Codex CLI 判斷逾時"));
      if (error.code === "ENOENT") return reject(new Error("找不到 Codex CLI"));
      if (/rate limit|usage limit|quota|too many requests/i.test(stdout + stderr)) return reject(new Error("Codex CLI 已達使用限額"));
      reject(new Error("Codex CLI 執行失敗，請確認登入與模型權限"));
    });
    child.stdin.on("error", () => {});
    child.stdin.end(input, "utf8");
  });
}

function envWithoutKeys() {
  return Object.fromEntries(Object.entries(process.env).filter(([key]) =>
    !/^(OPENAI_API_KEY|OPENAI_BASE_URL|CODEX_API_KEY)$/i.test(key)));
}

let versionPromise;
function version(command, options) {
  if (!versionPromise) versionPromise = run(command, ["--version"], options).then(s => s.trim())
    .catch(error => { versionPromise = null; throw error; });
  return versionPromise;
}

export async function runCodex(prompt, schema, { model, effort }) {
  const command = executable();
  const cwd = await mkdtemp(path.join(tmpdir(), "good-trader-codex-"));
  const options = { cwd, env: envWithoutKeys() };
  const schemaFile = path.join(cwd, "schema.json"), lastFile = path.join(cwd, "decision.json");
  try {
    const cliVersion = await version(command, options);
    await writeFile(schemaFile, JSON.stringify(schema), "utf8");
    const stdout = await run(command, [
      "--ask-for-approval", "never", "exec", "--ignore-user-config", "--ignore-rules",
      "--ephemeral", "--disable", "shell_tool", "-c", 'web_search="disabled"',
      "--sandbox", "read-only", "--skip-git-repo-check", "-C", cwd, "-m", model,
      "-c", "model_reasoning_effort=" + JSON.stringify(effort), "--output-schema", schemaFile,
      "--output-last-message", lastFile, "--json", "--color", "never", "-"
    ], options, prompt);
    const events = stdout.split("\n").filter(Boolean).map(line => {
      try { return JSON.parse(line); } catch { return null; }
    }).filter(Boolean);
    const usage = events.findLast(event => event.type === "turn.completed")?.usage ?? null;
    const modelTag = events.find(event => event.type === "thread.started")?.model ?? model;
    const rawText = await readFile(lastFile, "utf8").catch(() => "");
    let raw = null;
    try { raw = JSON.parse(rawText); } catch { /* caller rejects malformed outputs */ }
    return { raw, audit: raw === null ? { invalid_output: rawText.slice(0, 1000) } : {}, cliVersion, model: modelTag, usage };
  } finally {
    await rm(cwd, { recursive: true, force: true, maxRetries: 3 }).catch(() => {});
  }
}
