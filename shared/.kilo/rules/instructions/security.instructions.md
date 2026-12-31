---
description: "Use when handling imported paths and bundles, markdown/HTML rendering, local files, outbound media, logging, or any untrusted input."
applyTo: "**/*.cs"
---

# Security instructions

- Never trust imported file paths: resolve to full paths, ensure the result stays inside the intended content root, and reject `..`, `\`, NUL, absolute paths, and percent-encoded traversal.
- Markdown/HTML rendering must stay sanitized through an explicit allowlist. New tags or attributes require a deliberate policy change.
- Validate imported bundles/files and referenced assets before persisting them; treat contents as untrusted until validated at the border.
- Keep outbound behavior explicit and user-driven. Embedded media should stay on the allowlist of supported providers only.
- Do not log file contents, raw imported payloads, or unnecessary personally identifying data.
- Secrets never enter the repo, docs, or agent instructions; reference them by environment variable name only.
