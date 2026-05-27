# DAILYNEWS

OpenClaw plugin for generating the Dailynews PDF and sending it through the
configured OpenClaw channel.

The repository is intentionally minimal. Runtime code lives in
`openclaw-plugin/`; the root only contains project metadata, this README, and
the release workflow.

## OpenClaw

The plugin registers:

- tool: `dailynews_run`
- slash command: `/dailynews`
- webhook: `POST /plugins/dailynews`

On this host the OpenClaw cron jobs run it at `09:30` and `19:00`
(`Europe/Vienna`) and announce the generated PDF to Telegram.

## Local Check

```bash
cd /home/openclaw/safcontainer/DAILYNEWS/openclaw-plugin
npm run check
```

## Install From Checkout

```bash
openclaw plugins install --link /home/openclaw/safcontainer/DAILYNEWS/openclaw-plugin \
  --dangerously-force-unsafe-install
openclaw gateway restart
```

The plugin creates `openclaw-plugin/.venv` on first run unless
`autoSetupPython` is disabled in the plugin config.

## Release Zip

Plugin zips are built by GitHub Actions when a manual date tag is pushed. Use
the `YYYY.M.D` convention without leading zeroes, for example `2026.5.27`.
The same build also overwrites the moving `latest` release.

Download example:

```bash
gh release download 2026.5.27 \
  --repo safrano9999/DAILYNEWS \
  --pattern 'dailynews-openclaw-plugin.zip'

gh release download latest \
  --repo safrano9999/DAILYNEWS \
  --pattern 'dailynews-openclaw-plugin.zip'
```
