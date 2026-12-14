# Contributing

Thanks for helping make game-asset generation more reproducible. This project values small,
testable changes over large, speculative ones.

## Before you start

- Read the [architecture](https://github.com/JoeyHammoth/stable-diff-game-asset-generator/blob/main/docs/01-architecture.md),
  [domain model](https://github.com/JoeyHammoth/stable-diff-game-asset-generator/blob/main/docs/02-domain-model.md),
  and [pipeline stages](https://github.com/JoeyHammoth/stable-diff-game-asset-generator/blob/main/docs/04-pipeline-stages.md).
  Use the glossary's vocabulary in code, issues, and commit messages.
- Check the [modernization roadmap](https://github.com/JoeyHammoth/stable-diff-game-asset-generator/blob/main/docs/10-modernization-roadmap.md)
  and the issue tracker. If you are proposing a new model or pipeline stage, open an issue before
  writing code.
- For a security issue, follow the [security policy](https://github.com/JoeyHammoth/stable-diff-game-asset-generator/blob/main/SECURITY.md)
  and do not open a public issue.

## Development setup

```bash
python -m venv .venv
# activate the environment for your shell
python -m pip install --upgrade pip
python -m pip install -e ".[dev]"
```

Useful commands:

```bash
ruff check .
ruff format --check .
mypy
pytest -m "not slow and not gpu"   # fast loop
pytest -m "not gpu"                # what CI runs, including the subprocess tests
python tools/model_register.py check --docs docs/09-model-register.md
python tools/readme_facts.py check   # generated README blocks
python tools/docs_links.py           # relative links and anchors
mkdocs build --strict
```

The normal test suite must run with **no GPU, no ComfyUI, and no torch**. A test that needs a live
backend belongs behind `@pytest.mark.gpu` and must not enter the default CI job. `@pytest.mark.slow`
is for a test that spawns real processes: it keeps the local loop quick, and CI still runs it.

## The rules that make the project work

1. **No ComfyUI import in `src/sdga`.** The backend is reachable only over HTTP/WebSocket.
2. **No engine dependency.** Godot is a consumer of packs; the adapter emits data only.
3. **No absolute or machine-specific paths.** Configuration is project-relative.
4. **No untracked generation.** Every published file has a manifest entry and provenance.
5. **A gate or it didn't happen.** A new postprocess op ships with the gate that detects its
   absence; a new asset kind ships with its acceptance checks.
6. **Tests cross the seam.** Prefer `FakeBackend` and recorded HTTP/WS bodies over mocks of
   internals.
7. **No model weights, datasets, or secrets in the repository.** The `.gitignore` refuses common
   weight formats for a reason.

## Making a change

### Bug fix

1. Add a failing test that reproduces the bug.
2. Fix the cause, not the symptom. Do not weaken a gate or skip a test to get green.
3. Run the focused test, then the full GPU-free suite if the change crosses modules.
4. Update the relevant doc if the observable contract changed.

### New asset kind or postprocess op

- Define the spec fields and defaults.
- Add a recipe and its `requires` block.
- Add the postprocess chain and at least one gate.
- Add a fixture and a golden/property test.
- Add a fixture project path to `examples/` when the kind is user-facing.
- Document the new vocabulary in the domain model and the chain in the pipeline stages.
- Update the implementation plan evidence when the phase gate is met.

### New model profile

A model is not supported because it produced one good image. Follow the
[verification protocol](https://github.com/JoeyHammoth/stable-diff-game-asset-generator/blob/main/docs/08-pipeline-landscape-2026.md#7-verification-protocol-for-a-new-model-profile):

1. Add the model and each adapter to `model-register.yaml` with the owner's licence URL and an
   evidence level.
2. Add a recipe with declared nodes, model folders, output node, postprocess, and gates.
3. Run the live smoke on a real backend and record the profile (ComfyUI, torch, VRAM, filenames).
4. Compare gate measurements with the baseline; explain material drift.
5. Add a `@pytest.mark.gpu` test only for the live path; keep the contract test GPU-free.
6. Regenerate the register docs: `python tools/model_register.py render`.

Do not add a model row and call it support. Do not use non-commercial weights in a shipping
example. Do not train on art whose rights are not recorded.

### Documentation

- Put developer docs in `docs/`. The site is built from that directory with MkDocs Material.
- The root community files (`CONTRIBUTING.md`, `SECURITY.md`, `CODE_OF_CONDUCT.md`) are included
  into the site with snippets, so there is one source of truth.
- Keep claims testable. Say "verified on profile X" or "reported by the model card", not "state of
  the art".
- Avoid absolute paths, personal machine names, and credentials in examples.
- Regenerate generated pages instead of hand-editing them.

## Commits

- One logical change per commit.
- Use the imperative mood: `Add grid recovery gate`, not `Added` or `Adds`.
- Reference the issue or ticket when one exists.
- Keep generated output and source changes in separate commits when practical.
- Do not commit `runs/`, `packs/`, `.sdga/`, model weights, training data, or built sites.

## Pull requests

Use the pull request template. A good PR body contains:

- the behaviour change and why it is needed;
- a small diagram, tree, or diff sketch for a structural change;
- the exact commands run and their result;
- the merge risk (one-way or two-way door, blast radius);
- any follow-up issue rather than an unfinished hidden scope.

The default branch requires a green GPU-free CI run and a docs build. A reviewer may ask for a live
GPU run when the change touches a recipe, model requirement, or ComfyUI contract.

## Project board

The `StableDiff` project (#15) tracks the roadmap milestones with `Todo`, `In Progress`, and
`Done`. `gh project` asks for `read:org` and `read:discussion` scopes that a fine-grained token
does not have, so read and update it through the GraphQL API instead:

```bash
gh api graphql -f query='query { user(login: "JoeyHammoth") { projectV2(number: 15) {
  items(first: 60) { nodes { content { ... on Issue { number state title } } } } } } }'
```

Move an item when its issue changes state; a closed milestone is `Done`.

## Licensing

By contributing, you agree that your contribution is licensed under the repository's MIT licence.
You must have the right to submit it. Do not paste code, art, model weights, or datasets whose
licence is incompatible with this project.

## Code of conduct

Participation is governed by the
[Code of Conduct](https://github.com/JoeyHammoth/stable-diff-game-asset-generator/blob/main/CODE_OF_CONDUCT.md).
