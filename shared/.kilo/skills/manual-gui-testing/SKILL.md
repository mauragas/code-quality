---
name: manual-gui-testing
description: Manually test a desktop/GUI application end-to-end without disturbing the user's live desktop session, settings, or data. Use whenever a change needs manual verification beyond automated tests — Xvfb/isolated-display driving, screenshots, fake HOME/D-Bus isolation, staged installs, or D-Bus action activation.
---

# Manual GUI testing — isolated, never the live session

Each app is independent (own stack, own README). Read the app's `README.md` and the repo's `CONTRIBUTING.md` first; never assume another app's commands apply — build/test commands below are worked examples to adapt, not defaults.

## Golden rules — read before touching any GUI

1. **Never drive the user's live desktop session.** No `xdotool key/click/type` against the session `DISPLAY` (e.g. `:1`). Focus races are real: bare keys land in whatever window is focused — `ctrl+q` quits that app, `ctrl+w` closes its tab, `ctrl+a` selects text in an editor, typed text can corrupt a live note/data file. This is not hypothetical — it has happened in practice (a stray `ctrl+w` closed a VS Code editor tab during GUI testing).
2. **Isolate everything in a throwaway sandbox:**
   - Display: your own `Xvfb :99` (or next free number), never the session display.
   - `HOME` / `XDG_CONFIG_HOME` / `XDG_DATA_HOME`: fresh dirs under `/tmp`.
   - D-Bus: private `dbus-run-session` — also isolates dconf/GSettings and
     single-instance apps (a second launch on the user's bus just forwards to
     their running instance).
   - Install: staged `DESTDIR` install under `/tmp`, never overwrite the user's
     real install in `~/.local`.
3. **Verify focus/window before sending any input**, and screenshot-verify after each interaction instead of assuming it worked.
4. **Clean up and prove the real environment is untouched** (see end).

## Procedure

### 1. Baseline first

Run the app's existing checks before changes (commands in its README): build, test suite, typecheck/lint. Note pre-existing failures so they are not mistaken for regressions later.

### 2. Build + stage a sandbox install

Follow the app README's build, then stage the install under `/tmp` instead of the real prefix. Meson example:

```bash
meson compile -C <build-dir>
rm -rf /tmp/<app>-dest
DESTDIR=/tmp/<app>-dest meson install -C <build-dir>
```

Meson bakes the configure `--prefix` into launchers (e.g. GJS `imports.package.init` prefix). If you stage with DESTDIR, fix the staged launcher's prefix with `sed -i 's|<real-prefix>|/tmp/<app>-dest<real-prefix>|g'`. Other stacks (CMake, Cargo, npm, dotnet publish): stage into `/tmp` the same way and fix any baked-in install prefixes in staged launchers/scripts.

### 3. Isolated runner script

Write a small runner that owns the fake display, bus, and dirs:

```bash
#!/bin/bash
export DISPLAY=:99
export HOME=/tmp/<app>-home
export XDG_DATA_HOME=/tmp/<app>-dest/<prefix>/share
export XDG_CONFIG_HOME="$HOME/.config"
mkdir -p "$HOME"
glib-compile-schemas "$XDG_DATA_HOME/glib-2.0/schemas" 2>/dev/null || true
dbus-run-session -- bash -c '
  [ -n "$TEST_DATAFILE" ] && gsettings set <app-id> data-file-path "$TEST_DATAFILE"
  exec <staged-binary>' >>/tmp/<app>.log 2>&1
```

Start `Xvfb :99 -screen 0 1280x900x24` in the same script and kill both on exit (`trap`). Keep app output in a log file — portal/fuse/libEGL-DRI3 warnings on a private bus under Xvfb are environmental noise, not app failures.

### 4. Launch and activate deterministically

A `Gtk.Application` may not map windows until activated. Find its pid, read the bus address from `/proc/<pid>/environ`, then:

```bash
gdbus call --address "$BUS" --dest <app-id> \
  --object-path /<app-id-with-dots-as-slashes-and-hyphens-as-underscores> \
  --method org.gtk.Application.Activate "{}"
# e.g. io.github.example.my-app -> /io/github/example/my_app
```

Object paths use `_` where the app id has `-`.

### 5. Pick windows by pid + name, every time

```bash
for id in $(xdotool search --onlyvisible --name ".*" 2>/dev/null); do
  [ "$(xdotool getwindowpid $id 2>/dev/null)" = "$APPPID" ] && \
    echo "$id $(xdotool getwindowname $id)"
done
```

Never reuse a stale window id across calls, and always use `--onlyvisible` (utility/unmapped windows pollute results). Under Xvfb there is no WM: `windowactivate` (EWMH) silently fails — use `windowfocus` + a click into the widget, and `windowmove` to separate overlapping windows.

### 6. Prefer D-Bus actions over pixel clicks

GTK window actions (`win.*`) are exposed per window at `<app-path>/window/<n>` via `org.gtk.Actions`. Find the right window path by describing actions, not by assuming numbering:

```bash
gdbus call --address "$BUS" --dest <app-id> --object-path <app-path>/window/2 \
  --method org.gtk.Actions.DescribeAll   # grep for the action you need
gdbus call --address "$BUS" --dest <app-id> --object-path <window-path> \
  --method org.gtk.Actions.Activate "checkbox-list" "@av []" "{}"
```

Fall back to `xdotool` clicks only for things with no action (text caret placement, link pills). Measure click points from your own screenshots.

### 7. Input safety

- If you must send keys: first assert focus — `xdotool getactivewindow` + `getwindowname` + `getwindowpid` must be your test pid. On Xvfb this is safe anyway because the display is yours alone.
- `xdotool type -- "- leading dash text"` — the `--` matters, or leading `-` is parsed as an option.
- Some UI reveals on cursor/selection state, not hover (e.g. a link-action pill that appears only when the insert cursor is *inside* the link text). Read the relevant signal handlers before scripting clicks.

### 8. Fake the outside world instead of touching the user's apps

- **Links/openers:** create `fakebrowser.desktop` (`Exec=/tmp/fakebrowser.sh %u`, script appends `"$@"` to a log) in the sandbox `applications/` dir and run `xdg-mime default fakebrowser.desktop x-scheme-handler/http ...` with the fake HOME. Assert on the log instead of opening the user's real browser.
- **Data fixtures:** craft input files (JSON etc.) in `/tmp`, point the sandbox instance at them via its private-bus `gsettings`, quit gracefully, then assert on the rewritten file (valid entries kept, invalid dropped, shape preserved). Include edge cases: missing keys, invalid entries, empty file.
- Never point a test instance at the user's real data file, settings, or autostart entries — even read-only, an app may rewrite them on exit.

### 9. Screenshots

`scrot`/`import`/`ffmpeg` may be absent; `xwd -id <win>` works per-window (root captures can fail with BadColor/QueryColors on some displays). Decode XWD with PIL — header ints are big-endian: width=#4, height=#5, bytes_per_line=#12, ncolors=#19; pixels start at `header_size + ncolors*12`, decode as raw `BGRX` with the given bytes-per-line. View the PNGs and use them as ground truth for window contents and click coordinates.

### 10. Process management / user aborts

- Long silent `bash` calls look hung and users abort them. Write progress to a log file, keep sleeps short, and poll artifacts (screenshots, logs) from short calls. `background_process monitor` got stopped immediately for GUI scripts here; plain `start` + polling worked. A single `timeout N script` call also works when it finishes promptly.
- GUI apps sometimes exit silently between calls (focus oddities on a live display made this worse). One self-contained script per scenario (launch → interact → screenshot → quit → dump state) is more reliable than spreading steps across calls.
- Always kill the whole test tree afterwards (runner, Xvfb, portals) and remove `/tmp` staging when done.

### 11. Verify the real environment afterwards

```bash
pgrep -a -f <app>                 # user's instance still running, untouched
gsettings get <app-id> <changed-key>   # value unchanged from before tests
stat <user-data-file>             # mtime/content unchanged by your tests
```

Report honestly what was not tested live (e.g. Wayland-only paths, real browser opening) and substitute the closest safe verification.

## Coverage checklist (per app, adapt to its README)

- Happy path of the changed feature, end-to-end in the real UI.
- Empty/invalid/missing input; corrupt data file; missing device/file.
- Cancel/close mid-operation; quit and restart (persistence of saved state).
- Keyboard interaction where the feature is keyboard-driven.
- Note the environment: distro, desktop, X11/Wayland (or Xvfb) used.

## Keeping app-specific annexes local

Worked examples from one app (its exact checks, data-file shape, window-action names, fixture snippets) belong in that app's own docs or a repo-local skill — not in this general skill. When you derive such values during testing, record them with the app (README, docs, or a local `.kilo/skills` annex) and reference them from there.
