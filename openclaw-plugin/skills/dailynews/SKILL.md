---
name: dailynews
description: Generate the Dailynews PDF and send it as an attachment.
user-invocable: true
disable-model-invocation: true
command-dispatch: tool
command-tool: dailynews_run
command-arg-mode: raw
---

Generate the Dailynews PDF in the active workspace and return it as an attachment.
