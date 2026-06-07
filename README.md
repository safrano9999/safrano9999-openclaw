# DAILYNEWS

[![OpenClaw plugin](https://github.com/safrano9999/DAILYNEWS/actions/workflows/openclaw-plugin-release.yml/badge.svg)](https://github.com/safrano9999/DAILYNEWS/actions/workflows/openclaw-plugin-release.yml)

**Download (always the latest CI build):**
[`dailynews-latest.zip`](https://github.com/safrano9999/DAILYNEWS/releases/download/latest/dailynews-latest.zip)
· [`.sha256`](https://github.com/safrano9999/DAILYNEWS/releases/download/latest/dailynews-latest.zip.sha256)

OpenClaw plugin for generating the Dailynews PDF and sending it through the
configured OpenClaw channel.

The repository is intentionally minimal. Runtime code lives in the repository
root; the release workflow builds the plugin zip from those root files.

## OpenClaw

The plugin registers:

- tool: `dailynews_run`
- slash command: `/dailynews`
- webhook: `POST /plugins/dailynews`

Enter this to trigger webhook from inside container:
```bash
curl -sS -X POST -H "Authorization: Bearer ${OPENCLAW_GATEWAY_TOKEN}" "http://127.0.0.1:${OPENCLAW_GATEWAY_PORT:-18789}/plugins/dailynews"
```

On this host the OpenClaw cron jobs run it at `09:30` and `19:00`
(`Europe/Vienna`) and announce the generated PDF to Telegram.

## Local Check

```bash
cd /home/openclaw/safcontainer/DAILYNEWS
npm run check
```

## Install

Install or update to the latest CI build — one flow, always tracks `latest`:

```bash
gh release download latest --repo safrano9999/DAILYNEWS \
  --pattern 'dailynews-latest.zip*' --clobber
sha256sum -c dailynews-latest.zip.sha256
openclaw plugins install ./dailynews-latest.zip --force --dangerously-force-unsafe-install
openclaw gateway restart
```

The `latest` release always points at the newest CI build, so this never needs a
version bump. The plugin creates `.venv` on first run unless `autoSetupPython`
is disabled.

Local dev (clone + link, runs in place):

```bash
git clone https://github.com/safrano9999/DAILYNEWS.git
cd DAILYNEWS
openclaw plugins install --link "$(pwd)" \
  --dangerously-force-unsafe-install
openclaw gateway restart
```
