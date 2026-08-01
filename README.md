# safrano9999-openclaw-testing

Thin GHCR testing layer for the complete OpenClaw Beta 5 ephemeral runtime.

The image always builds from:

```text
ghcr.io/safrano9999/openclaw-ephemeral-testing:latest
```

and publishes as:

```text
ghcr.io/safrano9999/safrano9999-openclaw-testing:latest
```

OpenClaw acquisition, the deterministic asset overlay, NOTE installation, and
ephemeral runtime assembly belong exclusively to the base image. This
downstream does not repeat those steps.

The workflow is generated from `SCRIPTS/githubactions` and always builds with
fresh base metadata (`pull: true`, `no-cache: true`).
