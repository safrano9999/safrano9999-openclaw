# DAILYNEWS

> **Type:** standalone PDF generator with an optional OpenClaw plugin.
>
> The Python generator can run from a source checkout. The release ZIP is an
> OpenClaw plugin package, not a generic bare-metal installer.

[![OpenClaw plugin](https://github.com/safrano9999/DAILYNEWS/actions/workflows/openclaw-plugin-release.yml/badge.svg)](https://github.com/safrano9999/DAILYNEWS/actions/workflows/openclaw-plugin-release.yml)

DAILYNEWS collects configured news feeds, football fixtures and tables,
weather, and trend pages, then renders a timestamped PDF. The OpenClaw plugin
adds a tool, slash command, authenticated webhook, workspace-aware output, and
optional channel delivery.

## Features

- Configurable RSS/Atom news feeds with optional keyword filters.
- Football fixtures and league tables.
- Open-Meteo weather forecasts.
- Configurable regional trend sources.
- A4 PDF output with configurable colors, typography, margins, and item limits.
- Optional archive copy for standalone runs.
- OpenClaw tool `dailynews_run`.
- OpenClaw slash command `/dailynews`.
- Authenticated OpenClaw webhook at `POST /plugins/dailynews`.
- Optional outbound delivery through an OpenClaw channel adapter.

## Supported deployment modes

| Mode | Status | What is provided |
|---|---|---|
| Bare metal | **Supported** | Python CLI that generates PDFs from `config.json` |
| OpenClaw | **Supported** | Optional release ZIP with tool, command, webhook, and delivery integration |
| Hermes | **Not provided** | This repository contains no Hermes plugin, hook, or manifest |

The bare-metal mode is a one-shot generator. This repository does not ship a
standalone HTTP service or a systemd unit for DAILYNEWS.

## Releases

DAILYNEWS is a private repository. GitHub authentication with access to the
repository is required for the release page and downloads.

The [latest release](https://github.com/safrano9999/DAILYNEWS/releases/latest)
contains:

- [`dailynews-latest.zip`](https://github.com/safrano9999/safrano9999-openclaw/releases/download/DAILYNEWS%2Flatest/dailynews-latest.zip)
  · [SHA-256](https://github.com/safrano9999/safrano9999-openclaw/releases/download/DAILYNEWS%2Flatest/dailynews-latest.zip.sha256)

This ZIP is assembled and validated as an **OpenClaw plugin package**. For
bare-metal use, clone the source repository instead.

## Bare-metal installation

Authenticate GitHub CLI before cloning the private repository:

```bash
gh auth status
gh repo clone safrano9999/DAILYNEWS
cd DAILYNEWS
```

Create the Python environment:

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
```

Generate a PDF. Pass `config.json` explicitly when running from the repository
root:

```bash
.venv/bin/python generate.py \
  --config ./config.json \
  --output-dir ./DAILYNEWS
```

Write an additional date-and-edition archive copy:

```bash
.venv/bin/python generate.py \
  --config ./config.json \
  --output-dir ./DAILYNEWS \
  --archive
```

Use `--output /absolute/path/report.pdf` when the exact file name matters.

## OpenClaw installation

Authenticate GitHub CLI with an account that can read this private repository,
then download and verify the plugin:

```bash
gh auth status
gh release download latest \
  --repo safrano9999/DAILYNEWS \
  --pattern 'dailynews-latest.zip*' \
  --clobber
sha256sum -c dailynews-latest.zip.sha256
openclaw plugins install ./dailynews-latest.zip \
  --force \
  --dangerously-force-unsafe-install
openclaw gateway restart
```

The plugin creates `.venv` and installs `requirements.txt` on first use unless
`autoSetupPython` is disabled.

Run it through the slash command:

```text
/dailynews
```

Or call the gateway-authenticated webhook from the OpenClaw host or container:

```bash
curl -fsS -X POST \
  -H "Authorization: Bearer ${OPENCLAW_GATEWAY_TOKEN}" \
  "http://127.0.0.1:${OPENCLAW_GATEWAY_PORT:-18789}/plugins/dailynews"
```

The webhook returns JSON with the generated file path and delivery status.

## OpenClaw configuration

Plugin settings belong under `plugins.entries.dailynews.config`:

```json
{
  "plugins": {
    "entries": {
      "dailynews": {
        "enabled": true,
        "config": {
          "outputDirName": "DAILYNEWS",
          "autoSetupPython": true,
          "webhook": {
            "enabled": true,
            "path": "/plugins/dailynews",
            "agentId": "main"
          },
          "delivery": {
            "channel": "telegram",
            "target": "123456789"
          }
        }
      }
    }
  }
}
```

| Setting | Default | Purpose |
|---|---|---|
| `outputDirName` | `DAILYNEWS` | Workspace-relative or absolute PDF output directory |
| `pythonPath` | automatic | Explicit Python interpreter |
| `configPath` | packaged `config.json` | Alternate generator configuration |
| `autoSetupPython` | `true` | Create the plugin-local virtual environment |
| `webhook.enabled` | `true` | Register the HTTP route |
| `webhook.path` | `/plugins/dailynews` | Gateway route |
| `webhook.agentId` | `main` | Agent whose workspace receives webhook output |
| `webhook.workspaceDir` | automatic | Explicit workspace override |
| `delivery.channel` | `telegram` | OpenClaw outbound adapter |
| `delivery.target` | unset | Channel-specific recipient; delivery is disabled when absent |
| `delivery.accountId` | unset | Optional channel account |

The gateway route uses OpenClaw gateway authentication. Do not expose it
without the gateway's authentication layer.

## Generator configuration

Edit `config.json` to control:

- `design`: colors, font sizes, margins, and feed item count;
- `feeds`: source names, URLs, and keyword filters;
- `football`: fixture and table league identifiers;
- `weather`: location and IANA timezone;
- `trends`: regional source pages and item limits.

The default configuration is an example, not a fixed source contract. Feed,
sports, and trend providers can change their public endpoints or page formats.

## Operations

Generated OpenClaw PDFs are written below the selected agent workspace:

```text
<workspace>/<outputDirName>/Dailynews-YYYY.M.D-HH_MM.pdf
```

Standalone output uses the directory or exact file supplied on the command
line. Scheduling is external: use an OpenClaw cron job, a system timer, or
another scheduler to invoke the command or authenticated webhook.

## Security and storage

- The generator retrieves content from every URL configured in `config.json`.
  Review sources before running it in a trusted network.
- Generated PDFs can contain untrusted text and links from remote feeds.
- Keep the OpenClaw gateway token out of scripts committed to Git.
- Configure `delivery.target` only for the intended recipient.
- Generated PDFs and the plugin-local virtual environment are runtime data;
  back them up only when retention is required.

## Development and checks

Run the repository checks:

```bash
npm run check
```

This validates `index.js` with Node and compiles `generate.py`. To exercise the
full generator, run the bare-metal command with network access and inspect the
resulting PDF.

The release workflow publishes `dailynews-latest.zip` and its SHA-256 file only
for a version tag.
