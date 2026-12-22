# PR validation: what is checked automatically

Every PR goes through automatic checks before an IBM SME (PR Reviewer) looks at it.
**Contributors run the same checks on their machine first and fix every problem
before they open the PR.** A PR that fails CI cannot be merged, so fixing locally
saves a round trip. If CI is green, the SME knows the technical basics are right
and only needs to review the content.

## The flow

```mermaid
flowchart TD
    A[Contributor edits metadata or profile files] --> B[Local check<br/>pre-commit run --all-files]
    B -->|Problems| X[Fix by hand<br/>or with an AI agent]
    X --> B
    B -->|Clean| C[Open PR]
    C --> D[GitHub Actions run automatically]

    D --> E[Code Quality<br/>secret scan, lint, format]
    D --> F[Schema Validation<br/>rules in schemas/]

    E --> G{Both green?}
    F --> G
    G -->|No| H[Merge is blocked<br/>contributor fixes and pushes again]
    H --> D
    G -->|Yes| I[IBM SME reviews the content]
    I -->|Changes needed| A
    I -->|Approved| J[Merge]
```

## What each check proves

| Check | Tool | Proves | Where it runs |
|---|---|---|---|
| Secret scan | `detect-secrets`, `detect-private-key` | No passwords, tokens, API keys or private keys were added | Local and CI |
| Lint and format | `yamllint`, `shellcheck`, `shfmt`, whitespace hooks | Files follow the repo style and have no syntax errors | Local and CI |
| Syntax | `check-yaml`, `check-json` | YAML and JSON can be parsed | Local and CI |
| Schema validation | `validate-schemas` hook ([`scripts/validate_schemas.py`](../scripts/validate_schemas.py)) with `schemas/*.yaml` | Required fields are present, and values such as `kind`, `category`, `industries`, `hq` and `lifecycleStatus` are allowed | Local and CI |
| Reference checks | `validate-schemas` hook | Every `companyRef` points to an existing `companies/<slug>/profile.yaml`, open-source products that are imported (`spec.catalog`) have a non-empty, valid `schema.json` next to their `metadata.yaml` | Local and CI |

One command, `pre-commit run --all-files`, runs every check in this table.
CI runs the same hooks from the same [`.pre-commit-config.yaml`](../.pre-commit-config.yaml).

## What you need

| Tool | Version | Needed for |
|---|---|---|
| Git | any recent version | Cloning the repository |
| Python | 3.10 or later (CI uses 3.13) | Installing and running `pre-commit` |

Works on Windows, macOS and Linux. You do not need to install `yamllint`,
`shellcheck`, `shfmt`, `detect-secrets` or the schema validator packages yourself.
`pre-commit` downloads them into its own cache the first time it runs, so that
first run needs internet access.

## Set up pre-commit on your machine (once)

`pre-commit` is a tool that runs the repo's checks on your files. It reads the
rules from [`.pre-commit-config.yaml`](../.pre-commit-config.yaml), which is the
same file that CI uses. For background, see the official
[pre-commit introduction](https://pre-commit.com/#intro) and
[install guide](https://pre-commit.com/#install).

### A. Clone your fork

Fork the repository on GitHub, then clone your fork and go into it. All commands in
this guide run from the repository root.

```bash
git clone https://github.com/<your-github-user>/sovereign-core-catalog.git
cd sovereign-core-catalog
```

### B. Check the prerequisites

```bash
git --version
python --version      # 3.10 or later. If "python" is not found, use "python3" (or "py" on Windows)
```

### C. Install pre-commit

```bash
python -m pip install pre-commit==4.7.0
```

This is the version CI uses, so you get the same results. Other ways to install
(`pipx`, Homebrew, conda) are listed in the
[official install guide](https://pre-commit.com/#install).

### D. Check that it is installed

```bash
pre-commit --version
```

Expected output:

```text
pre-commit 4.7.0
```

If you see `pre-commit: command not found` (or "not recognized" on Windows), Python's
scripts folder is not on your `PATH`. Run it through Python instead, for example
`python -m pre_commit --version`, or fix your `PATH`.

### E. Turn on the git hook

```bash
pre-commit install
```

Expected output (the path may look slightly different on your system):

```text
pre-commit installed at .git/hooks/pre-commit
```

From now on the checks run on every `git commit` for the files you changed. If a
check fails, the commit is stopped so you can fix the problem first. Run this
command once in each clone.

### F. Download the hook tools (optional)

```bash
pre-commit install-hooks
```

This downloads the tools now instead of during your first commit. You can skip it,
because `pre-commit` does it automatically the first time it runs.

### G. Check that everything works

Run the checks on all files once. This is the same command you run before every PR
(see step 2 below):

```bash
pre-commit run --all-files
```

Each hook shows `Passed`, `Failed` or `Skipped`. A `Skipped` hook only means that no
file of its type was found, which is normal. If a hook fails, the message tells you
what to fix. See [step 3](#3-fix-what-is-reported).

### Keep it working

| Task | Command |
|---|---|
| Fix a broken or out-of-date hook cache (new hook versions are fetched automatically after you pull `main`) | `pre-commit clean` then `pre-commit run --all-files` |
| Run only one hook | `pre-commit run yamllint --all-files` |
| Run the IBM secret scan (`detect-secrets`) locally | `pre-commit run detect-secrets --all-files --show-diff-on-failure --color=always` |
| Run only the schema check (`validate-schemas`), which is what the GitHub Action does | `pre-commit run validate-schemas --all-files --color=always` |
| Run every rule in `.pre-commit-config.yaml` | `pre-commit run --all-files --show-diff-on-failure --color=always` |
| Run on the files you changed only | `pre-commit run --files <file> [<file> ...]` |
| Remove the git hook | `pre-commit uninstall` |

More commands are in the official
[command line reference](https://pre-commit.com/#usage).

## Contributor: before you raise a PR

Run these steps from the repository root, in any terminal. Do them in order, and
repeat steps 2 and 3 until everything passes. Set up pre-commit first (see above).

### 1. Check your setup

```bash
pre-commit --version
```

If this prints a version, go to step 2. If not, follow
[Set up pre-commit on your machine](#set-up-pre-commit-on-your-machine-once).

### 2. Run all checks

```bash
pre-commit run --all-files
```

This runs the lint, format, secret and schema checks together.

### 3. Fix what is reported

| What you see | What to do |
|---|---|
| `Failed` and files were modified (whitespace, line endings, final newline) | The hook fixed the files for you. Run `git add -u`, then run step 2 again |
| `Failed` with an error message | The hook only reports the problem. Fix the file by hand, or with an AI agent (see [Fix with an AI agent](#fix-with-an-ai-agent)). The table below explains each hook |
| Everything shows `Passed` | Go to step 4 |

The `validate-schemas` hook catches the errors that most often fail CI: a missing
required field, a wrong value for `category`, `industries`, `hq` or `lifecycleStatus`,
or a wrong type. Its error names the file, the field and the allowed values. Compare
your file with the annotated templates in `schemas/samples/`.

Each file type is checked against its own schema:

| File | Schema |
|---|---|
| Software `metadata.yaml` | `software-metadata-schema.yaml` |
| Hardware `metadata.yaml` | `hardware-metadata-schema.yaml` |
| Service `metadata.yaml` | `service-metadata-schema.yaml` |
| AI model `metadata.yaml` | `model-metadata-schema.yaml` |
| Golden pattern `metadata.yaml` | `golden-pattern-metadata-schema.yaml` |
| Company `profile.yaml` | `company-profile-schema.yaml` |
| Helm `values-mapping.yaml` | `sovereigncore-helm-mapping-schema.yaml` |

### 4. Open the PR

When `pre-commit run --all-files` passes with no changes, open the PR. CI will
then confirm the same result.

### What the hooks mean

| Failing hook | What it means | How to fix |
|---|---|---|
| `check-executables-have-shebangs` | A file is marked executable but has no `#!` first line | Add a shebang such as `#!/usr/bin/env bash`, or remove the executable bit: `chmod -x <file>` (on Windows also `git add --chmod=-x <file>`) |
| `shellcheck` | A shell script has a bug or risky pattern. The message gives the file, line and `SCxxxx` code | Fix the line. Look up the code at `https://www.shellcheck.net/wiki/SCxxxx`. For example, use `for _ in ...` for an unused loop variable (SC2034) |
| `shfmt` | A shell script is not formatted to the repo style. It prints a diff and does not change the file | Apply the diff by running `shfmt -w <file>` (install `shfmt` first), then `git add -u`. The indent style comes from `.editorconfig`, so do not pass `-i` or `-ci` |
| `yamllint` | A YAML file breaks a style rule | Fix the line the message names |
| `detect-secrets` | Something looks like a secret | Remove it and rotate it. If it is a false positive, ask a maintainer to update `.secrets.baseline` |
| `check-yaml`, `check-json` | The file cannot be parsed | Fix the syntax the message names (indentation, a missing quote or colon, a trailing comma in JSON) |
| `validate catalog files against schemas` | A file does not match its schema, a `companyRef` has no profile or a `spec.catalog` product has no valid `schema.json` | Fix the file named in the `ERROR:` line. Compare with `schemas/samples/` |

### Fix with an AI agent

You can let an AI coding agent (Bob, GitHub Copilot, Claude Code or similar) fix
the reported problems. Give it the failing output and the file. Example prompt:

```text
Run `pre-commit run --all-files` and fix every problem it reports in my files,
including schema errors. Use schemas/samples/ as the reference.
Only change my metadata or profile files. Do not change .pre-commit-config.yaml,
.yamllint.yaml, schemas/, scripts/ or the workflows. Run the command again until
it passes, then show me the diff.
```

Before you commit:

- Review the diff. The agent can fix format and schema errors, but it cannot tell
  whether your claims about the product are true. You are responsible for the content.
- Run `pre-commit run --all-files` yourself one last time.
- Do not paste secrets, tokens or internal URLs into an AI tool.

### Do not skip the checks

Do not use `git commit --no-verify`. CI runs the same `pre-commit` hooks, including
the schema check, so a skipped local check only moves the failure to your PR, where
it blocks the merge.

## Reviewer (IBM SME): what you can rely on

When both checks are green, these items from the PR template are already verified.
You don't need to check them by hand:

| PR template item | Verified by |
|---|---|
| Files conform to their schema | Schema Validation |
| `apiVersion` and `kind` are correct | Schema Validation |
| `lifecycleStatus`, `storefrontVisibility`, `availabilityState` use allowed values | Schema Validation |
| `category`, `industries` and `hq` use valid enum values | Schema Validation |
| `$ref` entries resolve to `common-definitions.yaml` | Schema Validation |
| No secrets, credentials or API keys | Code Quality (secret scan) |
| YAML and JSON are well formed and consistently formatted | Code Quality |

## Reviewer: what still needs a human

Automatic checks can't judge content. Review these yourself:

- Descriptions are accurate, and the claims about the product are true.
- Links, repositories and chart or image references point to the right place.
- Hardcoded internal URLs or environment-specific values (the secret scan doesn't catch these).
- The company profile referenced by `companyRef` matches the vendor. CI only checks that the profile file exists.
- The product belongs in the catalog, and the version and lifecycle status are correct.
- The Description and "Affected components" sections of the PR match the files changed.

## If a check fails in CI

Reproduce the failure on your machine, fix it, and push to the same branch. CI
runs again on every push and cancels the older run, so the PR updates by itself.

| Failing check | What to do |
|---|---|
| Secret scan | Remove the secret and rotate it. If it is a false positive, ask a maintainer to update `.secrets.baseline`. |
| Lint and format | Run `pre-commit run --all-files` locally, fix, and push. The CI log shows a diff for each failure. |
| Schema validation | Run `pre-commit run validate-schemas --all-files`. Read the error for the field name, then compare with `schemas/samples/`. |
| `ERROR: ... refers to <ref>, but <ref>/profile.yaml does not exist` | The `companyRef` points to a company that has no merged profile. Check the spelling, or merge the `[Company Join]` PR first. |
| `ERROR: ... schema.json is missing or empty` | An open-source product with a `spec.catalog` block needs a non-empty `schema.json` in the same version folder as its `metadata.yaml`. Add it. |
| `ERROR: ... schema.json is not valid JSON` | Fix the JSON syntax in the file the message names. |
