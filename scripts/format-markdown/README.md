# format-md

Automates markdown formatting for the entire repository.

## What it does

Runs in seven steps:

1. **Custom fixes** (not handled by markdownlint):
   - Replaces whitespace-only lines with truly empty lines
   - Aligns markdown table column separators vertically
2. **Learning structure and naming enforcement** (learning docs only):
   - Treats `learning/README.md` as the only top-level learning Markdown file
   - Requires grouped learning content to live under `learning/<path-name>/` where the folder name uses lowercase kebab-case
   - Requires each path folder to contain a `README.md` landing page
   - Normalizes path landing headings like `## Topics` to the canonical `## Modules`
   - Requires path `README.md` files to contain `## Modules` and `## Notes`
   - Requires path `README.md` files to link every local module file exactly once in filename order
   - Requires module filenames to match `NN-slug.md` or the repository's split-series form `NNx-slug.md`
   - Ensures each non-README learning module starts with an H1, inserting a filename-derived fallback H1 when one is missing
3. **Q&A structural formatting** (learning docs only, excludes `career-and-interviews.md` and `README.md`):
    - Recurses through `learning/**/*.md`, including grouped learning-path folders such as `learning/csharp-dotnet-fundamentals/` and `learning/azure-cosmos-db/`
    - Normalizes question formats to a consistent numeric bold question-line shape
       - Converts `**Question: ...?**`, `### N. **...?**`, `N. **...?**`, prefixed labels such as `**PQ1 (Scenario).** ...`, and inline `**...** **Short answer:** ...` patterns into `**N. Question text?**`
    - Renumbers question blocks with plain numeric labels only, so the rendered learning content uses one consistent numbering style across the file
    - Normalizes `**Short answer:**` to `**Answer:**`
    - Inserts `**Answer:**` after a question if the answer content starts immediately and no answer label is present already
      - Fixes C# code block indentation (1-space/3-space → 4-space)
      - Ensures `---` separator between Q&A blocks
      - Re-numbers questions sequentially across the whole file
      - Removes blank lines between consecutive table rows
4. **Table re-alignment** after structural changes
5. **`markdownlint --fix`** — auto-fixes all other enforced rules
6. **`markdownlint` check** — reports any issues that still require manual attention
7. **Learning structure validation** — fails the run if strict learning naming or landing-page conventions still do not match the repository rules after auto-fixes

> **Specialized tool:** this formatter is the maintainer's learning-repo
> formatter (Q&A renumbering, DP-420 split-file handling, strict `learning/`
> structure). It is intentionally separate from the generic consumer
> formatter synced via Track 2 (`shared/scripts/format-md.py`), which has
> its own simpler pipeline. Fixes to shared table/fence handling are applied
> to both; learning-specific rules live only here. DP-420 split validation
> reports mismatches as warnings (partial drafts must not abort the run);
> learning structure validation still fails the run. The tool is installable
> as the `format-md` CLI (see Usage); the legacy
> `python3 scripts/format-markdown/format-md.py` path still works through a shim.

## Requirements

- Python 3.10+
- Node.js with npm
- [`markdownlint-cli`](https://github.com/igorshubovych/markdownlint-cli)

### Installing Node.js via nvm (recommended)

`markdownlint-cli@0.48.0` requires Node.js 20+. Use nvm to install and manage Node versions.

```bash
# Install nvm
curl -o- https://raw.githubusercontent.com/nvm-sh/nvm/v0.40.1/install.sh | bash

# Reload shell config
source ~/.zshrc

# Install latest LTS Node (v24+)
nvm install --lts
```

If nvm warns about an incompatible `prefix` setting in `~/.npmrc`, run:

```bash
nvm use --delete-prefix v<version>
```

Set Node 24 LTS as the default for all new shells (quote the argument in zsh to prevent glob expansion):

```bash
nvm alias default 'lts/*'
nvm use default
node --version   # should show v24.x.x
```

### Installing markdownlint-cli

```bash
npm install -g markdownlint-cli
which markdownlint   # should point to ~/.nvm/versions/node/v24.x.x/bin/markdownlint
```

If a globally installed `markdownlint` exists but crashes under an older Node.js runtime (for example the `Invalid regular expression flags` crash from `string-width` on Node 18), the formatter automatically falls back to:

```bash
npm exec --yes --package=markdownlint-cli@0.44.0 -- markdownlint
```

So a working `npm` installation is enough for the formatter to complete even when the global `markdownlint` binary is incompatible with the active Node runtime.

> **Note:** If `which markdownlint` still points to `~/.local/bin/markdownlint`
> after installing, a stale binary from a previous system-Node install is shadowing
> the nvm one. Remove it manually:
>
> ```bash
> rm ~/.local/bin/markdownlint
> rm -rf ~/.local/lib/node_modules/markdownlint-cli
> ```

## Usage

Install the CLI once, from the repository root of a code-quality clone:

```bash
./scripts/format-markdown/install.sh
```

`install.sh` prefers `pipx install --force` for an isolated application install and falls back to `python3 -m pip install --user --upgrade`. It is safe to rerun.

Then run `format-md` from anywhere inside the target repository — the CLI auto-detects the repo root from the current directory by looking for `.git` or `.markdownlint.json`:

```bash
format-md
format-md docs/guide.md
format-md learning/security/01-security-and-authentication.md learning/testing/01-testing.md
```

Or format only the `learning/` subtree (useful after content migrations into grouped path folders):

```bash
format-md learning
```

The legacy script path keeps working with the same arguments (`python3 scripts/format-markdown/format-md.py ...`); it loads the installed implementation module `format_md.py` in this folder.
