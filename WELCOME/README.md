# WELCOME

Generated runtime documentation for safrano9999 containers, delivered through
an OpenClaw plugin.

> **Type:** container-oriented PDF generator plus OpenClaw plugin
>
> **Primary deployment:** OpenClaw inside a prepared safrano9999 container
>
> **Bare-metal scope:** the PDF generator can run directly, but no standalone service is provided
>
> **Hermes integration:** not included; mentioning a Hermes path in generated guidance is not a Hermes plugin

WELCOME builds `/README/welcome.pdf` from a value-free reference of known
configuration variables and their current non-secret runtime values. OpenClaw
exposes the document through `/start`, `/welcome`, and a gateway-authenticated
webhook.

## Features

- Generates an A4 runtime map as `welcome.pdf`.
- The PDF heading and chat response title read the running OS from `/etc/os-release` (for example, `Fedora45`). The configured container name remains unchanged in the runtime variable listing.
- Groups known variables into Environment, Configuration, Container, and Build
  sections.
- Excludes variable names marked `#secret` while building `ref.conf`.
- Includes current values only for names present in the value-free reference.
- Copies the container architecture paper to `/README/paper.pdf` when the
  image-provided source exists.
- Registers authenticated `/start` and `/welcome` OpenClaw commands.
- Registers `POST /plugins/welcome`.
- Optionally sends the generated PDF through an existing OpenClaw channel
  adapter.
- Uses no LLM and requires no model API key.

## Supported deployment modes

| Mode | Status | What is provided |
| --- | --- | --- |
| Bare metal | Limited but supported for PDF generation | `image/buildtime/container/welcome_ref.py` and `readme_welcome.py` can generate a local PDF. There is no standalone HTTP service or chat adapter. |
| OpenClaw | Supported; primary integration | Commands, authenticated webhook, media response, and optional channel delivery. |
| Hermes | Not included | No Hermes plugin, hook, or Hermes-specific entry point exists in this repository. |

## Releases

- [Latest release](https://github.com/safrano9999/WELCOME/releases/latest)
- [Download `welcome-latest.zip`](https://github.com/safrano9999/safrano9999-openclaw/releases/download/WELCOME%2Flatest/welcome-latest.zip)
  · [SHA-256](https://github.com/safrano9999/safrano9999-openclaw/releases/download/WELCOME%2Flatest/welcome-latest.zip.sha256)

The ZIP is an **OpenClaw plugin package**, not a generic bare-metal installer.
Bare-metal PDF generation uses a source checkout. WELCOME is a private
repository, so the release page and assets require GitHub authentication.

## Bare-metal PDF generation

Authenticate Git before cloning the private repository, then prepare Python:

```bash
git clone --depth 1 https://github.com/safrano9999/WELCOME.git
cd WELCOME
./scripts/setup-python.sh
```

Build a value-free reference from the example files belonging to a container or
configuration checkout:

```bash
python3 image/buildtime/container/welcome_ref.py /path/to/configuration-root ./ref.conf
```

Generate the PDF into a writable local directory:

```bash
mkdir -p "$PWD/output"
SAFRANO9999_README_DIR="$PWD/output" \
  .venv/bin/python readme_welcome.py
```

The result is `output/welcome.pdf`. The architecture paper is optional in this
mode because its canonical source path is image-specific.

This direct mode is a document generator only. It does not install container
services and does not provide `/start`, `/welcome`, or the webhook.

## OpenClaw installation

OpenClaw plugin API `2026.6.10` or newer is required. Authenticate the GitHub CLI
before downloading this private release:

```bash
gh auth status
tmp="$(mktemp -d)"
gh release download latest \
  --repo safrano9999/WELCOME \
  --pattern 'welcome-latest.zip*' \
  --dir "$tmp"
(cd "$tmp" && sha256sum -c welcome-latest.zip.sha256)
openclaw plugins install --force --dangerously-force-unsafe-install \
  "$tmp/welcome-latest.zip"
openclaw gateway restart
```

Before the first request, place a generated `ref.conf` in the plugin root. The
generic image buildtime runner invokes WELCOME's owner hook for each cumulative
image layer and prepares this file from that layer's example configuration. For
a source-linked manual installation, generate it from the WELCOME checkout
before linking the plugin:

```bash
python3 image/buildtime/container/welcome_ref.py /path/to/configuration-root ./ref.conf
```

The owner hook and its build helper belong to the container build context and
are intentionally not included in `welcome-latest.zip`.

The plugin creates `.venv` and installs its Python requirements on first use
unless `autoSetupPython` is disabled.

For local plugin development:

```bash
./scripts/setup-python.sh
openclaw plugins install --link "$(pwd)" \
  --dangerously-force-unsafe-install
openclaw gateway restart
```

## Configuration

The OpenClaw plugin accepts:

```json
{
  "plugins": {
    "entries": {
      "welcome": {
        "enabled": true,
        "config": {
          "autoSetupPython": true,
          "delivery": {
            "channel": "telegram",
            "target": "TELEGRAM_CHAT_ID"
          }
        }
      }
    }
  }
}
```

| Plugin field | Purpose |
| --- | --- |
| `autoSetupPython` | Creates `.venv` and installs `requirements.txt` when needed. |
| `delivery.channel` | OpenClaw outbound channel; default `telegram`. |
| `delivery.target` | Channel-specific destination. The webhook does not deliver when absent. |
| `delivery.accountId` | Optional OpenClaw channel account ID. |

| Runtime variable | Purpose |
| --- | --- |
| `CONTAINER_NAME` | Instance name in the runtime variable listing; fallback title when OS metadata is unavailable. |
| `SAFRANO9999_README_DIR` | Output directory for direct generation; defaults to `/README`. |

The plugin generates `/README/welcome.pdf` and stages a copy at
`<OpenClaw state directory>/media/welcome/welcome.pdf` for channel delivery.
Both commands and the webhook use this managed media path.
Container deployments should retain the default output path.

## Operations

### OpenClaw commands

```text
/start
/welcome
```

Both commands require authenticated OpenClaw access. They regenerate the PDF
and return it to the originating conversation.

### OpenClaw gateway webhook

```bash
curl -fsS -X POST \
  -H "Authorization: Bearer ${OPENCLAW_GATEWAY_TOKEN}" \
  "http://127.0.0.1:${OPENCLAW_GATEWAY_PORT:-18789}/plugins/welcome"
```

The route accepts only `POST`, requires gateway authentication, regenerates the
PDF, and returns JSON containing the local path. If `delivery.target` is set, it
also sends a title and the PDF through the configured OpenClaw channel adapter.

### Container systemd integration

WELCOME no longer ships a repository-owned systemd unit. Container startup
generates the welcome document through the central `START_INIT` flow after the
runtime configuration is ready, so there is no separate Fedora 45 systemd
asset for this repository.

### Container buildtime integration

`image/buildtime/container/run` is WELCOME's executable owner hook for the
generic Fedora image buildtime contract. The runner supplies two required
paths:

- `FEDORA_BUILDTIME_EXAMPLES_DIR` points to the current layer's cumulative,
  value-free example files.
- `FEDORA_BUILDTIME_REPOSITORY_DIR` points to this repository in the image.

The hook validates its owner path and writes `ref.conf` into that repository by
calling `image/buildtime/container/welcome_ref.py`. It contains no layer
selection or repository-name special case. Re-running it for a downstream
layer replaces `ref.conf` with the reference generated from that layer's
cumulative examples.

## Security and storage

- `image/buildtime/container/welcome_ref.py` stores variable names only; it never copies values into
  `ref.conf`.
- A `#secret` marker immediately before an assignment excludes that variable
  name from the reference.
- The PDF does contain current values for non-secret referenced variables.
  Mark sensitive fields correctly and review generated documents before
  sharing them.
- OpenClaw channel delivery uses the existing channel adapter. WELCOME contains
  no Telegram credentials of its own.
- The webhook is gateway-authenticated. Do not expose an unauthenticated copy
  of the route.
- `/README/welcome.pdf` is regenerated and should be treated as ephemeral
  runtime documentation. `ref.conf` is generated and ignored by Git.
- The repository contains no Hermes adapter. Text in the generated PDF about a
  possible Hermes-backed workspace is operational guidance only.

## Development and checks

```bash
./scripts/setup-python.sh
npm run check
```

The check validates the buildtime hook and OpenClaw adapter syntax and compiles
the PDF generator. To exercise reference generation manually:

```bash
python3 image/buildtime/container/welcome_ref.py /path/to/configuration-root /tmp/welcome-ref.conf
```
