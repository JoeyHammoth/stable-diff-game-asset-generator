# Contributing

**Canonical:** [CONTRIBUTING.md](https://github.com/JoeyHammoth/stable-diff-game-asset-generator/blob/main/CONTRIBUTING.md)
and the site's [Contributing](https://joeyhammoth.github.io/stable-diff-game-asset-generator/contributing/) page.

The short version: branch from `main`, keep the change focused, add a test when behaviour changes,
run `ruff check .`, `ruff format --check .`, `mypy`, `pytest -m "not gpu"` and
`mkdocs build --strict`, then open a pull request that says how it was verified. New models need a
register entry, a profile and evidence — not just a name.

Security reports follow
[SECURITY.md](https://github.com/JoeyHammoth/stable-diff-game-asset-generator/blob/main/SECURITY.md),
never a public issue.
