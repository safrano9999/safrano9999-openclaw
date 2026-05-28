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

On this host the OpenClaw cron jobs run it at `09:30` and `19:00`
(`Europe/Vienna`) and announce the generated PDF to Telegram.

## Local Check

```bash
cd /home/openclaw/safcontainer/DAILYNEWS
npm run check
```

## Install From Checkout

```bash
openclaw plugins install --link /home/openclaw/safcontainer/DAILYNEWS \
  --dangerously-force-unsafe-install
openclaw gateway restart
```

The plugin creates `.venv` on first run unless
`autoSetupPython` is disabled in the plugin config.

## Release Zip

Plugin zips are built by GitHub Actions when a manual date tag is pushed. Use
the `YYYY.M.D` convention without leading zeroes, for example `2026.5.27`.
The same build also overwrites the moving `latest` release.

Download example:

```bash
gh release download 2026.5.27 \
  --repo safrano9999/DAILYNEWS \
  --pattern 'dailynews-latest.zip'

gh release download latest \
  --repo safrano9999/DAILYNEWS \
  --pattern 'dailynews-latest.zip'
```
