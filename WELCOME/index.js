import { spawn } from "node:child_process";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { randomUUID } from "node:crypto";
import { definePluginEntry } from "openclaw/plugin-sdk/plugin-entry";

const pluginRoot = path.resolve(fileURLToPath(new URL(".", import.meta.url)));
const helper = path.join(pluginRoot, "readme_welcome.py");
const setupScript = path.join(pluginRoot, "scripts", "setup-python.sh");
const venvPython = path.join(pluginRoot, ".venv", "bin", "python");
const outputPath = "/README/welcome.pdf";
const webhookPath = "/plugins/welcome";

const configSchema = {
  type: "object",
  additionalProperties: false,
  properties: {
    autoSetupPython: { type: "boolean", default: true },
    delivery: {
      type: "object",
      additionalProperties: false,
      properties: {
        channel: { type: "string", default: "telegram" },
        target: { type: "string" },
        accountId: { type: "string" },
      },
    },
  },
};

function isRecord(value) {
  return value !== null && typeof value === "object" && !Array.isArray(value);
}

function readString(value) {
  return typeof value === "string" && value.trim() ? value.trim() : undefined;
}

function readPluginConfig(ctx) {
  if (isRecord(ctx?.pluginConfig)) return ctx.pluginConfig;
  const config = ctx?.getRuntimeConfig?.() ?? ctx?.runtimeConfig ?? ctx?.config;
  const entry = isRecord(config?.plugins?.entries?.welcome)
    ? config.plugins.entries.welcome
    : undefined;
  return isRecord(entry?.config) ? entry.config : {};
}

function title() {
  let name = readString(process.env.CONTAINER_NAME) ?? os.hostname();
  try {
    const release = fs.readFileSync("/etc/os-release", "utf8");
    const value = (key) => release.match(new RegExp(`^${key}=["']?([^"'\\r\\n]+)["']?$`, "m"))?.[1];
    name = value("ID") === "fedora" && value("VERSION_ID")
      ? `Fedora${value("VERSION_ID")}` : value("PRETTY_NAME") ?? name;
  } catch { /* Keep the instance name when OS metadata is unavailable. */ }
  return `Welcome to ${name} by safrano9999`;
}

function run(command, args, cwd = pluginRoot) {
  return new Promise((resolve, reject) => {
    const child = spawn(command, args, { cwd, env: process.env, stdio: ["ignore", "pipe", "pipe"] });
    let stdout = "";
    let stderr = "";
    child.stdout.on("data", (chunk) => { stdout += chunk.toString("utf8"); });
    child.stderr.on("data", (chunk) => { stderr += chunk.toString("utf8"); });
    child.on("error", reject);
    child.on("close", (code) => {
      if (code === 0) resolve(stdout);
      else reject(new Error((stderr || stdout || `exit ${code}`).trim()));
    });
  });
}

async function python(api) {
  if (readPluginConfig(api).autoSetupPython === false) return "python3";
  if (!fs.existsSync(venvPython)) await run(setupScript, []);
  return venvPython;
}

async function ensurePdf(api) {
  await run(await python(api), [helper]);
  if (!fs.existsSync(outputPath)) throw new Error(`WELCOME PDF missing: ${outputPath}`);
  const mediaDir = path.join(api.runtime.state.resolveStateDir(), "media", "welcome");
  fs.mkdirSync(mediaDir, { recursive: true, mode: 0o700 });
  const mediaPath = path.join(mediaDir, "welcome.pdf");
  const temporary = path.join(mediaDir, `${randomUUID()}.tmp`);
  try {
    fs.copyFileSync(outputPath, temporary);
    fs.renameSync(temporary, mediaPath);
  } finally {
    fs.rmSync(temporary, { force: true });
  }
  return mediaPath;
}

async function deliver(api, pdf) {
  const delivery = isRecord(readPluginConfig(api).delivery) ? readPluginConfig(api).delivery : {};
  const target = readString(delivery.target);
  if (!target) return false;
  const channel = readString(delivery.channel) ?? "telegram";
  const adapter = await api.runtime.channel.outbound.loadAdapter(channel);
  const cfg = api.runtime.config?.current?.() ?? api.config;
  const account = readString(delivery.accountId) ? { accountId: delivery.accountId } : {};
  if (!adapter?.sendMedia) throw new Error(`No media adapter configured for ${channel}`);
  if (adapter.sendText) await adapter.sendText({ cfg, to: target, text: title(), ...account });
  await adapter.sendMedia({
    cfg,
    to: target,
    text: "welcome.pdf",
    mediaUrl: pdf,
    mediaLocalRoots: [path.dirname(pdf)],
    forceDocument: true,
    ...account,
  });
  return true;
}

function sendJson(res, status, body) {
  res.statusCode = status;
  res.setHeader("content-type", "application/json; charset=utf-8");
  res.end(`${JSON.stringify(body, null, 2)}\n`);
}

async function commandReply(api) {
  const pdf = await ensurePdf(api);
  return {
    text: title(),
    mediaUrl: pdf,
    mediaLocalRoots: [path.dirname(pdf)],
  };
}

export default definePluginEntry({
  id: "welcome",
  name: "WELCOME",
  description: "Returns the generated container welcome documentation.",
  configSchema,
  register(api) {
    for (const name of ["start", "welcome"]) {
      api.registerCommand({
        name,
        description: "Show the container welcome documentation.",
        acceptsArgs: false,
        requireAuth: true,
        handler: async () => commandReply(api),
      });
    }
    api.registerHttpRoute({
      path: webhookPath,
      auth: "gateway",
      match: "exact",
      replaceExisting: true,
      async handler(req, res) {
        if (req.method !== "POST") {
          res.setHeader("allow", "POST");
          sendJson(res, 405, { ok: false, error: "method_not_allowed" });
          return true;
        }
        try {
          const pdf = await ensurePdf(api);
          const delivered = await deliver(api, pdf);
          sendJson(res, 200, { ok: true, path: pdf, media: `MEDIA:${pdf}`, delivered });
        } catch (error) {
          api.logger.error?.(`WELCOME webhook failed: ${error instanceof Error ? error.message : String(error)}`);
          sendJson(res, 500, { ok: false, error: error instanceof Error ? error.message : String(error) });
        }
        return true;
      },
    });
  },
});
