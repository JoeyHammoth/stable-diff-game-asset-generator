# Contributing

**Canonical:** [CONTRIBUTING.md](https://github.com/JoeyHammoth/stable-diff-game-asset-generator/blob/main/CONTRIBUTING.md) ·
[Contributing on the site](https://joeyhammoth.github.io/stable-diff-game-asset-generator/contributing/)

The short version: branch from `main`, keep the change focused, add a test when behaviour changes,
run the checks, then open a pull request that says how it was verified.

## Local loop

```bash
python -m venv .venv
python -m pip install -e ".[dev]"
ruff check .
ruff format --check .
mypy
pytest -m "not gpu"
mkdocs build --strict
python tools/docs_links.py
python tools/wiki_sync.py --check
```

Windows uses `.venv\Scripts\activate` and `.venv\Scripts\python`; CI runs on Linux.

## Where a change starts

- **A module or backend seam** — `docs/01-architecture.md`, then `src/sdga/`.
- **A postprocess op, gate or stage** — `docs/04-pipeline-stages.md` for the algorithm and threshold.
- **A model profile or new claim** — the verification protocol in
  `docs/08-pipeline-landscape-2026.md`, a row in `model-register.yaml`, and a live-smoke profile.
- **A word or contract** — `docs/02-domain-model.md` and `docs/03-contracts-and-schemas.md`.
- **The README, site or wiki** — `docs/documentation-map.md`; run `python tools/readme_facts.py
  render` after a test-count change and `python tools/wiki_sync.py` after editing `CHANGELOG.md`
  or the roadmap.

## Review rules

- A red check is the point of the check. Fix the cause and keep the assertion.
- A number in the README or on the site comes from the code; regenerate it rather than typing it.
- New models need a register entry, a profile and evidence — not just a name.
- Do not commit `runs/`, `packs/`, `.sdga/`, built sites, model weights or data.
- Security reports follow
  [SECURITY.md](https://github.com/JoeyHammoth/stable-diff-game-asset-generator/blob/main/SECURITY.md),
  never a public issue.
