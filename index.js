import { spawn } from "node:child_process";
import fs from "node:fs";
import { access, mkdir } from "node:fs/promises";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { definePluginEntry } from "openclaw/plugin-sdk/plugin-entry";

const pluginRoot = path.resolve(fileURLToPath(new URL(".", import.meta.url)));
const generatorPath = path.join(pluginRoot, "generate.py");
const defaultConfigPath = path.join(pluginRoot, "config.json");
const requirementsPath = path.join(pluginRoot, "requirements.txt");
const venvDir = path.join(pluginRoot, ".venv");
const venvPython = path.join(venvDir, "bin", "python");
const defaultWebhookPath = "/plugins/dailynews";

const configSchema = {
  type: "object",
  additionalProperties: false,
  properties: {
    outputDirName: {
      type: "string",
      default: "DAILYNEWS",
      description: "Workspace-relative directory for generated PDFs.",
    },
    pythonPath: {
      type: "string",
      description: "Optional Python interpreter path.",
    },
    configPath: {
      type: "string",
      description: "Optional Dailynews config.json path.",
    },
    autoSetupPython: {
      type: "boolean",
      default: true,
      description: "Create .venv and install Python requirements on first run.",
    },
    webhook: {
      type: "object",
      additionalProperties: false,
      description: "Plugin-owned webhook that generates Dailynews in the main agent workspace.",
      properties: {
        enabled: {
          type: "boolean",
          default: true,
        },
        path: {
          type: "string",
          default: defaultWebhookPath,
        },
        agentId: {
          type: "string",
          default: "main",
          description: "Agent whose workspace receives the generated PDF.",
        },
        workspaceDir: {
          type: "string",
          description: "Explicit workspace override for the webhook.",
        },
      },
    },
    delivery: {
      type: "object",
      additionalProperties: false,
      description: "Optional outbound destination used by the webhook.",
      properties: {
        channel: {
          type: "string",
          default: "telegram",
        },
        target: {
          type: "string",
          description: "Telegram chat id or another channel-specific destination.",
        },
        accountId: {
          type: "string",
          description: "Optional channel account id.",
        },
      },
    },
  },
};

const toolParameters = {
  type: "object",
  additionalProperties: true,
  properties: {
    raw: {
      type: "string",
      description: "Raw slash command arguments.",
    },
    workspaceDir: {
      type: "string",
      description: "Override output workspace.",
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
  if (isRecord(ctx?.pluginConfig)) {
    return ctx.pluginConfig;
  }
  const config = ctx.getRuntimeConfig?.() ?? ctx.runtimeConfig ?? ctx.config;
  const entries = isRecord(config?.plugins) && isRecord(config.plugins.entries)
    ? config.plugins.entries
    : undefined;
  const entry = isRecord(entries?.dailynews) ? entries.dailynews : undefined;
  return isRecord(entry?.config) ? entry.config : {};
}

function readRuntimeConfig(ctx) {
  return ctx.getRuntimeConfig?.() ?? ctx.runtimeConfig ?? ctx.config ?? {};
}

function expandHome(raw) {
  if (!raw.startsWith("~/")) {
    return raw;
  }
  return path.join(process.env.HOME ?? process.cwd(), raw.slice(2));
}

function resolveWorkspaceDir(ctx, params) {
  const configured = readString(params.workspaceDir);
  const runtimeWorkspace = resolveAgentWorkspaceDir(readRuntimeConfig(ctx), "main");
  const workspace =
    configured ??
    readString(ctx.workspaceDir) ??
    runtimeWorkspace ??
    readString(ctx.agentDir) ??
    readString(process.env.OPENCLAW_WORKSPACE_DIR) ??
    process.cwd();
  return path.resolve(expandHome(workspace));
}

function resolveOutputDir(ctx, workspaceDir) {
  const cfg = readPluginConfig(ctx);
  const outputDirName = readString(cfg.outputDirName) ?? "DAILYNEWS";
  if (path.isAbsolute(outputDirName)) {
    return path.resolve(outputDirName);
  }
  return path.resolve(workspaceDir, outputDirName);
}

function resolveAgentWorkspaceDir(config, agentId) {
  const normalizedAgentId = readString(agentId) ?? "main";
  const agents = isRecord(config?.agents) ? config.agents : {};
  const list = Array.isArray(agents.list) ? agents.list : [];
  const entry = list.find((item) => isRecord(item) && item.id === normalizedAgentId);
  const entryWorkspace = isRecord(entry) ? readString(entry.workspace) : undefined;
  const defaultWorkspace = isRecord(agents.defaults) ? readString(agents.defaults.workspace) : undefined;
  return entryWorkspace ?? defaultWorkspace;
}

function timestampName(date = new Date()) {
  const pad = (value) => String(value).padStart(2, "0");
  return `Dailynews-${date.getFullYear()}.${date.getMonth() + 1}.${date.getDate()}-${pad(date.getHours())}_${pad(date.getMinutes())}.pdf`;
}

async function exists(filePath) {
  try {
    await access(filePath);
    return true;
  } catch {
    return false;
  }
}

function runProcess(command, args, options = {}) {
  return new Promise((resolve) => {
    const child = spawn(command, args, {
      cwd: options.cwd,
      env: { ...process.env, PYTHONUNBUFFERED: "1", ...options.env },
      signal: options.signal,
      stdio: ["ignore", "pipe", "pipe"],
    });
    let stdout = "";
    let stderr = "";
    let timedOut = false;
    const timer = options.timeoutMs
      ? setTimeout(() => {
          timedOut = true;
          child.kill("SIGTERM");
        }, options.timeoutMs)
      : undefined;
    child.stdout?.on("data", (chunk) => {
      stdout += chunk.toString("utf8");
    });
    child.stderr?.on("data", (chunk) => {
      stderr += chunk.toString("utf8");
    });
    child.on("error", (error) => {
      if (timer) {
        clearTimeout(timer);
      }
      resolve({ code: -1, stdout, stderr: `${stderr}${error.message}`, timedOut });
    });
    child.on("close", (code) => {
      if (timer) {
        clearTimeout(timer);
      }
      resolve({ code: code ?? -1, stdout, stderr, timedOut });
    });
  });
}

async function setupPython(signal) {
  const bootstrapPython = readString(process.env.DAILYNEWS_BOOTSTRAP_PYTHON) ?? "python3";
  const create = await runProcess(bootstrapPython, ["-m", "venv", venvDir], {
    cwd: pluginRoot,
    signal,
    timeoutMs: 120_000,
  });
  if (create.code !== 0) {
    throw new Error(`Python venv setup failed: ${create.stderr || create.stdout}`);
  }
  const install = await runProcess(venvPython, ["-m", "pip", "install", "-r", requirementsPath], {
    cwd: pluginRoot,
    signal,
    timeoutMs: 300_000,
  });
  if (install.code !== 0) {
    throw new Error(`Python requirements install failed: ${install.stderr || install.stdout}`);
  }
}

async function resolvePython(ctx, signal) {
  const cfg = readPluginConfig(ctx);
  const configured = readString(cfg.pythonPath) ?? readString(process.env.DAILYNEWS_PYTHON);
  if (configured) {
    return expandHome(configured);
  }
  if (await exists(venvPython)) {
    return venvPython;
  }
  const autoSetup = cfg.autoSetupPython !== false || process.env.DAILYNEWS_AUTO_SETUP === "1";
  if (autoSetup) {
    await setupPython(signal);
    return venvPython;
  }
  return "python3";
}

async function runDailynews(ctx, params, signal) {
  const cfg = readPluginConfig(ctx);
  const workspaceDir = resolveWorkspaceDir(ctx, params);
  const outputDir = resolveOutputDir(ctx, workspaceDir);
  const outputPath = path.join(outputDir, timestampName());
  const python = await resolvePython(ctx, signal);
  const configPath = path.resolve(expandHome(readString(cfg.configPath) ?? defaultConfigPath));

  await mkdir(outputDir, { recursive: true });

  const result = await runProcess(
    python,
    [generatorPath, "--config", configPath, "--output", outputPath],
    {
      cwd: workspaceDir,
      signal,
      timeoutMs: 480_000,
    },
  );

  if (result.code !== 0) {
    const tail = `${result.stderr}\n${result.stdout}`.trim().slice(-3000);
    throw new Error(`Dailynews generation failed: ${tail || `exit code ${result.code}`}`);
  }
  if (!fs.existsSync(outputPath)) {
    throw new Error(`Dailynews generation finished but PDF is missing: ${outputPath}`);
  }

  return outputPath;
}

function createDailynewsTool(ctx) {
  return {
    name: "dailynews_run",
    label: "Dailynews",
    displaySummary: "Generate a Dailynews PDF and attach it to the reply.",
    description: "Generate the Dailynews PDF in the active workspace and return it as media.",
    parameters: toolParameters,
    async execute(_toolCallId, params, signal) {
      const outputPath = await runDailynews(ctx, isRecord(params) ? params : {}, signal);
      return {
        content: [
          {
            type: "text",
            text: `Dailynews erzeugt.\nMEDIA:${outputPath}`,
          },
        ],
        details: {
          path: outputPath,
        },
      };
    },
  };
}

function sendJson(res, statusCode, payload) {
  res.statusCode = statusCode;
  res.setHeader("Content-Type", "application/json; charset=utf-8");
  res.end(`${JSON.stringify(payload, null, 2)}\n`);
}

async function deliverDailynewsIfConfigured(api, outputPath) {
  const delivery = isRecord(readPluginConfig(api).delivery) ? readPluginConfig(api).delivery : {};
  const target = readString(delivery.target);
  if (!target) {
    return false;
  }
  const channel = readString(delivery.channel) ?? "telegram";
  const adapter = await api.runtime.channel.outbound.loadAdapter(channel);
  if (adapter?.sendMedia) {
    await adapter.sendMedia({
      cfg: api.runtime.config?.current?.() ?? api.config,
      to: target,
      text: "Dailynews",
      mediaUrl: outputPath,
      mediaLocalRoots: [path.dirname(outputPath)],
      forceDocument: true,
      ...(readString(delivery.accountId) ? { accountId: delivery.accountId } : {}),
    });
    return true;
  }
  if (adapter?.sendText) {
    await adapter.sendText({
      cfg: api.runtime.config?.current?.() ?? api.config,
      to: target,
      text: `Dailynews erzeugt.\nMEDIA:${outputPath}`,
      ...(readString(delivery.accountId) ? { accountId: delivery.accountId } : {}),
    });
    return true;
  }
  throw new Error(`No outbound adapter configured for ${channel}.`);
}

function resolveWebhookConfig(api) {
  const cfg = readPluginConfig(api);
  const webhook = isRecord(cfg.webhook) ? cfg.webhook : {};
  if (webhook.enabled === false) {
    return null;
  }
  const pathValue = readString(webhook.path) ?? defaultWebhookPath;
  const workspaceDir =
    readString(webhook.workspaceDir) ??
    resolveAgentWorkspaceDir(readRuntimeConfig(api), readString(webhook.agentId) ?? "main") ??
    readString(process.env.OPENCLAW_WORKSPACE_DIR) ??
    process.cwd();
  return {
    path: pathValue,
    workspaceDir,
  };
}

function registerDailynewsWebhook(api) {
  const webhook = resolveWebhookConfig(api);
  if (!webhook) {
    return;
  }

  api.registerHttpRoute({
    path: webhook.path,
    auth: "gateway",
    match: "exact",
    replaceExisting: true,
    async handler(req, res) {
      if (req.method !== "POST") {
        res.setHeader("Allow", "POST");
        sendJson(res, 405, { ok: false, error: "method_not_allowed" });
        return true;
      }
      try {
        const outputPath = await runDailynews(
          {
            config: api.config,
            pluginConfig: api.pluginConfig,
            workspaceDir: webhook.workspaceDir,
          },
          {},
        );
        const delivered = await deliverDailynewsIfConfigured(api, outputPath);
        sendJson(res, 200, {
          ok: true,
          path: outputPath,
          media: `MEDIA:${outputPath}`,
          delivered,
        });
      } catch (error) {
        api.logger.error?.(`dailynews webhook failed: ${error instanceof Error ? error.message : String(error)}`);
        sendJson(res, 500, {
          ok: false,
          error: error instanceof Error ? error.message : String(error),
        });
      }
      return true;
    },
  });
  api.logger.info?.(`dailynews webhook registered at ${webhook.path}`);
}

export default definePluginEntry({
  id: "dailynews",
  name: "Dailynews",
  description: "Generates a Dailynews PDF and returns it as an OpenClaw attachment.",
  configSchema,
  register(api) {
    api.registerTool((ctx) => createDailynewsTool(ctx), { names: ["dailynews_run"] });
    api.registerCommand({
      name: "dailynews",
      description: "Generate the Dailynews PDF and send it as media.",
      acceptsArgs: false,
      requireAuth: true,
      handler: async (ctx) => {
        const outputPath = await runDailynews(
          {
            config: api.config,
            pluginConfig: api.pluginConfig,
            workspaceDir: readString(ctx?.workspaceDir) ?? readString(ctx?.agentDir),
          },
          {},
        );
        return { text: `Dailynews erzeugt.\nMEDIA:${outputPath}` };
      },
    });
    registerDailynewsWebhook(api);
  },
});
