# Distribution and Packaging

> Status: **research/decision record** — investigated 2026-12-18. No registry publish has happened
> yet. This page compares distribution channels and lists the smallest steps to publish `sdga` as
> an installable package.

## Question

Can this project be packaged so people can install and use it from a registry, such as npm?

**Short answer:** yes, but the registry is **PyPI**, not npm. This is a Python CLI application
with a console script, and it already builds a valid pure-Python wheel. npm is a JavaScript
registry; wrapping a Python CLI there would still require Python on the user's machine and would
add a second release channel for little benefit.

## What exists today (verified 2026-12-18)

| Check | Result |
|---|---|
| Package metadata | [`pyproject.toml`](https://github.com/JoeyHammoth/stable-diff-game-asset-generator/blob/main/pyproject.toml) declares name `sdga`, version `0.1.0`, Python `>=3.11`, dependencies `PyYAML>=6.0` and `Pillow>=10.0`, and the console script `sdga = sdga.cli:main`. |
| Wheel build | `python -m pip wheel . --no-deps` produced `sdga-0.1.0-py3-none-any.whl` (161,448 bytes, 58 files). It contains only the `sdga` Python package and `dist-info` metadata, `LICENSE`, and `NOTICE`. |
| Clean install | Installing that wheel into a fresh venv from a different directory worked: `sdga --version` printed `sdga 0.1.0`, `sdga --help` listed the commands, and `sdga doctor --project <repo>/examples` ran against the checked-in example project. |
| Repo data in the wheel | **No.** `examples/`, `recipes/`, `profiles/`, and `palettes/` are repository directories, not package data. A user who installs only the wheel has no starter project to pass to `--project`. |
| Releases | `git tag -l` and `gh release list` are both empty. The [release workflow](https://github.com/JoeyHammoth/stable-diff-game-asset-generator/blob/main/.github/workflows/release.yml) builds, `twine check`s, and attaches the sdist/wheel to a GitHub Release on a `v*` tag, but no tag has been pushed, so no release artifact exists yet. |
| Registry names | `GET https://pypi.org/pypi/sdga/json` returns `404 Not Found`; so do `stable-diff-game-asset-generator` on PyPI and `sdga` and `stable-diff-game-asset-generator` on the npm registry. The names are not registered at that date. |

The release workflow does not upload to PyPI. Publishing to a registry is therefore not a rewrite;
it is packaging cleanup plus a release-pipeline addition.

## Options

| Option | Who it serves | Cost and caveats | Verdict |
|---|---|---|---|
| **PyPI (wheel + sdist)** | Python users, CI, artists using `pipx` or `uvx` | One pending Trusted Publisher on PyPI, one publish job in `release.yml`, and a starter-project fix. | **Recommended.** This is Python's equivalent of npm. |
| **GitHub Releases / direct wheel / git URL** | Early adopters before PyPI | Works today with `pip install <wheel-url>` or `pipx install 'git+https://…'`, but there is no tagged release yet, and users must know the URL. | Useful fallback; keep attaching wheels to GitHub Releases after PyPI publish. |
| **npm wrapper** | Node/JavaScript users | npm packages need a `package.json`; `bin` maps a command to an executable file and `npx` runs it. A wrapper would have to find or install Python 3.11+, `Pillow`, and `PyYAML`, then run `sdga`. That adds a second release channel, a download step, and another supply-chain surface. | **Not recommended** unless a Node audience asks for it. |
| **Docker image (GHCR)** | CI runners and reproducible team setups | Adds a container build and registry image; does not replace a local install. | Optional later; good for a self-hosted runner image. |
| **conda-forge / Homebrew** | Conda or macOS package users | Each needs its own recipe and maintenance; low value at 0.1.0. | Later, only if users ask. |
| **Standalone binaries** (PyInstaller or similar) | Users with no Python at all | Per-OS builds, larger artifacts, and `Pillow` packaging work. The project targets Python users and ComfyUI already has its own environment. | Skip for now. |

### Why not rewrite for npm?

The project's value is in the Python code and its 566-test GPU-free suite. npm packages are
described by `package.json` and may expose executable files through `bin`; they do not run Python
natively. A Node package could only be a launcher around the Python tool. If embedding in a
JavaScript pipeline becomes a real requirement, a documented CLI or local HTTP contract around the
installed tool is cleaner than shipping a hidden Python bootstrapper inside npm.

## Recommended path

### 1. Keep the package shape

`sdga` is a CLI tool that is also importable as a Python library. The console script and module
layout already work from a wheel. Do not rename the project to fit a registry; publish under the
name `sdga` on PyPI while it is free. There is no documented public library API yet
(`sdga.__init__` exports only `__version__`), so describe it as a CLI package, not a framework.
If a stable library API is wanted later, it needs its own contract and tests.

### 2. Make an installed package usable without a git clone

This is the main gap. The README and [Getting started](getting-started.md) start with `git clone`
so `examples/` exists. A wheel-only user has no `sdga.toml`, assets, recipes, or palette.

Pick one:

- Add an `sdga init DIR` command that writes a minimal fake-backend starter project from templates
  shipped inside the wheel (for example via `importlib.resources` and setuptools package data).
  This is the most friendly option: `pipx install sdga` followed by `sdga init mygame`.
- Or ship a starter template directory as package data and document how to copy it.
- Or make the docs' non-contributor path explicitly clone the repository or copy `examples/`.

Whichever is chosen, verify it from a clean venv outside the repository: install the wheel, run
the starter command, then `sdga doctor`, `sdga run`, `sdga publish`, and `sdga validate` without
touching the checkout.

### 3. Make the version one value

`pyproject.toml` and `src/sdga/__init__.py` both contain `0.1.0`. A release tag, the package
version, and `sdga --version` can drift apart. Use one source — for example setuptools dynamic
metadata (`version = { attr = "sdga.__version__" }`) or read the version from installed package
metadata — and make the release tag `v<version>` match before publishing.

### 4. Publish with Trusted Publishing

1. The owner creates a **pending Trusted Publisher** in the PyPI account settings for project
   name `sdga`, repository owner `JoeyHammoth`, repository
   `stable-diff-game-asset-generator`, workflow `release.yml`, and environment `pypi`.
   PyPI's pending publisher can create a new project on first upload, but it does **not** reserve
   the name until that first upload succeeds.
2. Add a publish job to `release.yml` that runs after the build job on a tag push. It needs
   `environment: pypi`, `permissions: id-token: write`, and the official PyPA action
   `pypa/gh-action-pypi-publish@release/v1`, pinned to a commit SHA like every other action in
   this repository (see [`SECURITY.md`](https://github.com/JoeyHammoth/stable-diff-game-asset-generator/blob/main/SECURITY.md)).
3. Rehearse on TestPyPI first if the owner wants a dry run. Keep the existing GitHub Release
   upload so users can still download `sdga-<version>-py3-none-any.whl` and the sdist.
4. After the first publish, verify from a clean machine: `pipx install sdga`,
   `uv tool install sdga`, or `uvx sdga --version`, then run the starter project through doctor,
   run, publish, and validate.

Trusted Publishing uses short-lived OIDC tokens and avoids storing a long-lived PyPI API token.
It is PyPI's recommended method.

### 5. Fix the README on PyPI

PyPI uses the `readme` file as the project's long description. The built wheel's metadata still
contains relative links such as `.github/assets/banner-dark.svg` and 16 `docs/...` links. PyPI
does not resolve relative links to the GitHub repository; they would point at `pypi.org/...`.
Before publishing, either use absolute URLs in the README or give `pyproject.toml` a PyPI-friendly
README (for example a generated copy with links rewritten to the documentation site and GitHub).
`twine check` verifies rendering, not link targets, so check the PyPI page by hand after upload.

### 6. Update install docs only after publish

Once the package is live, show the shortest install paths at the top of the README and
[Getting started](getting-started.md):

```bash
pipx install sdga          # or: uv tool install sdga
uvx sdga --version         # one-off run without installing
pip install sdga           # inside an existing virtual environment
```

Keep the git-clone and editable-install path under a contributor heading. Add a PyPI badge only
after the package exists; do not add an invented or placeholder badge.

## Owner decisions and manual steps

| Step | Who | Why it blocks publishing |
|---|---|---|
| Create the PyPI account/pending Trusted Publisher for `sdga` | Repository owner | Publishing needs the account and the trusted publisher record. |
| Decide the starter-project path (`sdga init` vs shipped template vs clone-only docs) | Owner/maintainer | `pip install sdga` is not a friendly first run without a project to point at. |
| Approve the first release tag and whether to test on TestPyPI | Owner | `release.yml` only triggers on `v*` tags; the repository currently has no tags. |
| Decide whether an npm wrapper is wanted at all | Owner | The recommendation is no; this can stay closed unless a Node user asks. |

## Sources

- PyPI JSON API (used to check whether a name is registered):
  <https://docs.pypi.org/api/json>
- PyPI Trusted Publishing:
  <https://docs.pypi.org/trusted-publishers/> and
  <https://docs.pypi.org/trusted-publishers/creating-a-project-through-oidc/>
- Python Packaging User Guide, publishing from GitHub Actions:
  <https://packaging.python.org/guides/publishing-package-distribution-releases-using-github-actions-ci-cd-workflows>
- Official PyPA publish action: <https://github.com/pypa/gh-action-pypi-publish>
- `uv` tools (`uv tool install`, `uvx`): <https://docs.astral.sh/uv/guides/tools/> and
  <https://docs.astral.sh/uv/concepts/tools/>
- `pipx` and `uv tool` comparison: <https://pipx.pypa.io/latest/explanation/comparisons.html>
- npm package format (`package.json`, `bin`) and `npx`:
  <https://docs.npmjs.com/cli/v12/configuring-npm/package-json>,
  <https://docs.npmjs.com/about-packages-and-modules>,
  <https://docs.npmjs.com/cli/v12/commands/npx>
- PyPI-friendly README and relative-link limitation:
  <https://packaging.python.org/guides/making-a-pypi-friendly-readme>,
  <https://github.com/pypa/packaging-problems/issues/752>
- setuptools dynamic metadata:
  <https://setuptools.pypa.io/en/latest/userguide/pyproject_config.html>
