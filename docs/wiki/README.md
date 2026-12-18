# Wiki source

These files are the source of the repository wiki. They are reviewed here, in the main repository,
and published to `JoeyHammoth/stable-diff-game-asset-generator.wiki.git` by
`.github/workflows/wiki.yml` when this directory changes on `main`.

- Page names are `Title-Case-With-Hyphens`; `_Sidebar.md` and `_Footer.md` are GitHub conventions.
- The docs site is canonical for guides and reference. A wiki page links to it instead of copying it.
- Footnotes are not rendered in wikis, so none are used here.
- Images use absolute URLs, because relative paths resolve inside the wiki repository, not this one.
- `Changelog.md` and `Roadmap.md` are generated from `CHANGELOG.md` and
  `docs/10-modernization-roadmap.md` by `tools/wiki_sync.py`; edit the sources and run the tool.
- GitHub wikis render LaTeX math (`$...$`, `$$...$$`) and Mermaid fences natively, the same
  syntax the README and the docs site use.

The workflow needs a `WIKI_TOKEN` secret (a token that can push to the wiki) because the default
`GITHUB_TOKEN` may not be allowed to push to a wiki repository. When the secret is absent the job
logs a notice and exits successfully rather than failing `main`.
