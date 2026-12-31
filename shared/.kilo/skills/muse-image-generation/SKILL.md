---
name: muse-image-generation
description: >-
  Generate or edit images with Muse Image via the fal MCP
  (meta/muse-image-2) or the direct Meta Model API
  (muse-image-2.0): routes, auth troubleshooting, billing
  approval gates, WebP-to-PNG handling, and mandatory visual
  QA. Use when generating any picture/illustration asset, or
  when fal OAuth / generate_image fails. Repo-specific
  description catalogs and naming rules layer on top locally.
---

# Muse Image generation — fal MCP and direct Meta API

Two routes exist. Try fal first when authenticated; the direct Meta API is the fallback that works without fal OAuth. Repo-specific layers (prompt catalogs, file naming, style rules) live in the consuming repo's own skill/docs — this skill covers the general generation workflow only.

## Route A: fal MCP (preferred when authenticated)

- Server `fal` (`https://mcp.fal.ai/mcp-relay`) registered in Kilo MCP settings; tools `fal_get_model_schema`, `fal_run_model`, `fal_upload_file` appear only after OAuth and a new session.
- Text-to-image: `fal_run_model` model `meta/muse-image-2`, `prompt` = full prompt, `output_format: "png"` (optional `image_size`/`aspect_ratio`).
- Editing: `meta/muse-image-2/edit` with `image_urls` (`fal_upload_file` for local files; set `image_size` on edits to keep the input size, otherwise the result may come back larger).
- Runs are billed per image — approval prompts for `run_model`/`upload_file` are the spend gate; never batch without the user's go-ahead on scope/count.
- Do **not** route Muse Image 2 through Kilo's built-in `generate_image` tool: Muse Image 2 is served only by the Images API (`/v1/images/generations`, `/v1/images/edits`), not the Responses/Chat APIs `generate_image` calls. It also fails when no provider is logged in.

## Route B: direct Meta Model API (no fal OAuth needed)

```text
POST https://api.meta.ai/v1/images/generations
Authorization: Bearer <key>   Content-Type: application/json
{"model": "muse-image-2.0", "prompt": "..."}
-> 200 {"data": [{"b64_json": "<base64 WebP>"}]}
```

- Key source: the `meta.key` entry Kilo already stores in `~/.local/share/kilo/auth.json`, or a `MODEL_API_KEY` environment variable the user set themselves. **Never print, log, commit, or echo the key value** — load it in-process and report only its presence/length class. If no key exists, the user must add one; do not invent one and do not ask them to paste it into chat if avoidable.
- Response bytes are **WebP despite any extension**: decode base64 and convert to PNG (Pillow) before writing a `.png` asset.
- Output size is model-chosen when `size` is omitted (up to ~2.6 MP observed); an optional exact `"WxH"` size is accepted.
- Edits: `POST /v1/images/edits` with the same auth; keep input size explicitly to avoid unexpected upscaling.

## Authentication troubleshooting

| Symptom                                                                                                      | Cause                                                                 | Fix                                                                                  |
| ------------------------------------------------------------------------------------------------------------ | --------------------------------------------------------------------- | ------------------------------------------------------------------------------------ |
| `generate_image`: "No image generation provider available…"                                                  | Built-in tool has no provider, and is the wrong route for Muse anyway | Use fal or route B; or log in to Kilo / set `OPENROUTER_API_KEY` for non-Muse models |
| No `fal_*` tools in session                                                                                  | fal MCP not connected in this session                                 | Complete OAuth (below), then start a **new session**                                 |
| `~/.local/share/kilo/mcp-auth.json` → `fal` has only `clientInfo`, `codeVerifier`, `oauthState`, `serverUrl` | OAuth started but never completed — no token stored                   | Complete the Connect flow                                                            |
| Route B returns 401                                                                                          | Stored `meta` key missing/expired/not a Meta Image API key            | User adds/refreshes their own `MODEL_API_KEY`                                        |

fal OAuth (Kilo Code VS Code extension): Settings → MCP → `fal` → **Connect** (CLI: `kilo mcp auth fal`; TUI: `/mcps`). Complete browser sign-in, approve access, confirm the fal account has credits, verify token fields now exist under `fal` in `mcp-auth.json` (key names only, never values), start a new session, confirm `fal_get_model_schema` works.

## Mandatory visual QA (read every generated image)

View each output with the read tool before reporting. Reject/regenerate when:

- any body part, hand, foot, or equipment is cropped (retry prompt adds "entire subject fully inside the frame with margin on all sides; nothing cropped");
- the requested subject/pose/phase is wrong, or multiple poses/people appear;
- named elements are misidentified, miscolored, or not visible from the chosen camera;
- requested equipment/props are not actually contacted/used (handles floating, pads near but not touching) — retry adds "in direct solid contact, every part solidly connected, nothing floats";
- color appears anywhere the prompt restricts it, the background is wrong, or text/labels/artifacts appear.

Retry **once** with the strengthened prompt. Keep whichever version is better: back up the first output before overwriting, restore it if the retry is worse, and clean up backups. Report remaining flaws honestly instead of claiming perfection — complex scenes are where image models struggle most.

## Report

Per image: filename, pixel size, route used (fal vs Meta API), QA verdict/flaws, and auth state accurately (e.g. "generated via direct Meta API with the Kilo-stored `meta` key; fal OAuth still incomplete") so the user knows what to authenticate next time.
