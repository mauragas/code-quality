---
name: kilo-browser-automation
description: >-
  Set up, update, and use Kilo's built-in browser automation
  (Integrated Browser / browser_open and the kilo-playwright
  MCP): system-Chrome vs Playwright-Chromium toggles, exact
  Chromium revision installs after extension updates, and
  manual web smoke-testing. Use when browser_open fails with
  Chrome/Chromium not found or after a Kilo extension update.
---

# Kilo browser automation — surfaces, setup, repair

Kilo has two extension-owned browser surfaces plus any project Playwright suite. They use **different browsers and different settings keys** — confusing them is the usual cause of "Google Chrome was not found" after a toggle was flipped.

## The three surfaces — do not confuse them

| Surface                                                    | Where it runs                                                | Setting keys                                                                                          | Browser it needs                                                                            |
| ---------------------------------------------------------- | ------------------------------------------------------------ | ----------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------- |
| Integrated Browser (`browser_open`, Agent Manager preview) | Extension host, Settings > Experimental > Browser Automation | `kilo-code.new.experimental.browserAutomation` + `kilo-code.new.agentManager.browser.useSystemChrome` | System Google Chrome, or Playwright Chromium matching the bundled `playwright-core`         |
| Built-in Playwright MCP (`kilo-playwright`)                | Settings > Web Tools > Browser Automation                    | `kilo-code.new.browserAutomation.enabled` + `kilo-code.new.browserAutomation.useSystemChrome`         | System Chrome (`--browser chrome`) or the Chromium `@playwright/mcp` manages itself         |
| Project Playwright suite                                   | Terminal / VS Code tasks                                     | Project config (e.g. `playwright.config.*`)                                                           | The Chromium revision pinned by the project's Playwright version — separate from both above |

The two **Use System Chrome** toggles look identical but write different keys; the extension only migrates the MCP value to the Integrated Browser key at activation when the latter is unset. Set both keys consistently in user `settings.json` — that is the reliable repair.

## What "compatible Playwright Chromium" means

Not any Chromium, and not the Snap/distro `chromium` binary: the exact browser build revision recorded in the bundled `playwright-core` package's `browsers.json` (`chromium` and `chromium-headless-shell` revisions, expected under `~/.cache/ms-playwright/` on Linux). Other revisions in the cache (e.g. from the project suite) do not satisfy the Integrated Browser. The Integrated Browser does not install browsers itself; installing the matching build is a required one-time step, repeated after any extension update that changes the bundled revision.

## Setup (one-time per machine)

1. Enable the features: Settings > Experimental → Browser Automation (`kilo-code.new.experimental.browserAutomation`); optionally Settings > Web Tools → Enable browser automation (`kilo-code.new.browserAutomation.enabled`).
2. Choose one browser story and set **both** toggles the same way:
   - **System Google Chrome:** install Google Chrome
     (`google-chrome-stable` on Linux; Snap `chromium` does
     not count), leave both toggles on.
   - **Playwright Chromium:** turn both toggles off (or set
     `kilo-code.new.agentManager.browser.useSystemChrome`
     and `kilo-code.new.browserAutomation.useSystemChrome`
     to `false` in user `settings.json`), then install the
     matching build (next step).
   - WSL: the browser runs in the Linux extension host;
     Windows-installed Chrome does not count. Keep the dev
     server inside WSL so `localhost` is correct.
3. Install the compatible Chromium (Option B) — discover the extension and required revision, then install with its bundled CLI:

```bash
ls -d ~/.vscode/extensions/kilocode.kilo-code-*-linux-x64

python3 -c "
import json,pathlib,glob
ext=sorted(glob.glob(str(pathlib.Path.home()/'.vscode/extensions/kilocode.kilo-code-*-linux-x64')))[-1]
pkg=pathlib.Path(ext)/'dist/node_modules/playwright-core'
print('extension:', ext)
print('playwright-core:', json.loads((pkg/'package.json').read_text())['version'])
for b in json.loads((pkg/'browsers.json').read_text())['browsers']:
    if 'chromium' in b['name']:
        print(b['name'], b['revision'], b.get('browserVersion'))
"

node "<extension path>/dist/node_modules/playwright-core/cli.js" install chromium
```

Verify both executables exist under `~/.cache/ms-playwright/` (`chromium-<revision>/…/chrome` and `chromium_headless_shell-<revision>/…/chrome-headless-shell`). On minimal Linux, missing system libraries may need `install-deps chromium` (sudo/apt). Windows/macOS extension paths differ; the procedure is identical.

## Update procedure (after a Kilo extension update)

Symptoms: `browser_open` suddenly reports Chrome/Chromium not found right after the extension updated.

1. Re-run the discovery snippet; compare the new required revision with `ls ~/.cache/ms-playwright/`.
2. Install the new build via the **new** extension path's bundled CLI. Old revisions are harmless leftovers.
3. Re-check both `useSystemChrome` keys in user `settings.json`.
4. Re-run the smoke check. Do not "repair" this by reinstalling project-suite browsers — that Playwright version is independent.

## Manual test workflow

1. **Reuse a running host first** (`curl` the canonical URL); otherwise start it via the repo's documented task/command and wait for its ready signal. Never debug two hosts bound to the same port.
2. Open the page with `browser_open` (HTTP on `localhost`/`127.0.0.1` and public HTTPS only; no credentials in URL, no private remote destinations).
3. Check semantics before the screenshot: status `ready`, final URL, page title, main headings. First screenshots may show a loading shell (e.g. a SPA bootstrap screen) captured before hydration — judge the live panel, and if the shell persists, confirm host/assets still serve (HTTP
   200) before calling it a failure.
4. Exercise the flow in the live panel; use **Select element** to attach element references to the next message.
5. State the state assumption: fresh profile shows first-run onboarding; reused profile keeps prior local state (localStorage/cookies). Reset deliberately when the test needs a clean slate.
6. Report: how the host was started, URL/title/headings rendered, console errors or failed requests if shown, and the state assumption. Keep the panel open when the user wants to continue manually.

Automated regression coverage stays in the project suite; manual Kilo browser checks are for exploration and visual proof, not a replacement for those tests.

## Troubleshooting

| Symptom                                                | Likely cause                                              | Fix                                                                                           |
| ------------------------------------------------------ | --------------------------------------------------------- | --------------------------------------------------------------------------------------------- |
| `Google Chrome was not found…`                         | Toggle on (unset defaults on), no Google Chrome installed | Install Google Chrome, or set both `useSystemChrome` keys `false` + install matching Chromium |
| `Playwright Chromium was not found…`                   | Toggle off but required revision missing from cache       | Bundled-CLI install for the current extension revision                                        |
| `Executable doesn't exist…` from a Playwright consumer | That consumer needs its own revision                      | Install with **that consumer's** Playwright, not Kilo's CLI                                   |
| One toggle off, still uses Chrome                      | Two surfaces, two keys                                    | Set both keys consistently in user `settings.json`                                            |
| Worked before, broke after update                      | Bundled `playwright-core` revision changed                | Follow the Update procedure                                                                   |
| Page stuck on loading shell                            | Screenshot before hydration, or host/assets died          | Wait and re-open; curl root URL and JS bundle; check host logs                                |
| Port already in use                                    | Another host instance running                             | Reuse it if it is the target app; otherwise stop the conflicting process and restart          |
