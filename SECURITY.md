# Security Policy

## Supported versions

| Version | Supported |
|---|---|
| `main` | Yes |
| Latest tagged release | Yes |
| Older releases | Best effort; upgrade first |

The project is pre-1.0. Security fixes land on `main` and in the next tagged release.

## Reporting a vulnerability

**Do not open a public issue for a suspected vulnerability.**

Use GitHub's private vulnerability reporting:

1. Open the repository's **Security** tab.
2. Choose **Report a vulnerability**.
3. Include the affected version/commit, a minimal reproduction, impact, and any suggested fix.

If private reporting is unavailable, contact the maintainer at the address in the repository's
commit metadata. Do not include secrets, model weights, or personal data in a report.

You can expect an acknowledgement within **72 hours** and a status update within **7 days**. These
are best-effort targets for a small project, not a service-level agreement.

## Scope

In scope:

- the `sdga` package, CLI, schemas, and pack writer;
- GitHub Actions workflows and repository configuration;
- dependency and supply-chain issues;
- path traversal, unsafe archive extraction, or unexpected file writes;
- credential leakage or unsafe logging;
- cache/manifest integrity bypasses;
- cross-site scripting in generated review HTML.

Out of scope:

- the aesthetic quality or factual accuracy of generated art;
- vulnerabilities in ComfyUI, custom nodes, model weights, or third-party services (report them
  upstream, but tell us if `sdga` makes exploitation easier);
- prompts that produce offensive content without a code-level bypass;
- denial of service from deliberately enormous local inputs on a trusted machine;
- issues that require an already-compromised host.

## Safe harbour

We will not pursue legal action for good-faith research that:

- stays within your own accounts and infrastructure;
- avoids privacy violations, data destruction, and service disruption;
- gives us reasonable time to remediate before public disclosure.

## Handling secrets

The generator has no API credentials. The opt-in live workflows read repository secrets for a
ComfyUI URL and model filenames. Never commit:

- GitHub tokens or `.env` files;
- model weights or training datasets;
- private reference art;
- prompts containing confidential project information.

A pack contains prompts and hashes. Treat every pack as public when choosing what to generate.

## Supply chain

Third-party actions are pinned to a full commit SHA, with the release in a trailing comment:

```yaml
- uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1 # v7.0.1
```

The pinned releases run on Node 24, which needs Actions Runner v2.327.1 or newer; GitHub-hosted
runners meet that, so a self-hosted runner must too.

**Why.** A tag or branch is mutable: whoever controls the action's repository can point `v4` at a
new commit, and the next workflow run executes it with this repository's token. A commit SHA cannot
move. The comment keeps the pin readable and is what Dependabot matches on.

**Reviewing an update.** Dependabot opens the bump because the `github-actions` ecosystem is
configured in `.github/dependabot.yml`. Minor and patch bumps arrive grouped in one pull request
and majors in another, so a Node runtime refresh is reviewed as the set of pins it moves; the
group is a delivery detail, not a lighter review. For each pin bump:

1. Check that the comment is a release, not a branch or a pre-release.
   A `vN` bump that only raises the Node runtime still gets this review, because the runtime is a
   runner requirement as much as a convenience.
2. Confirm the SHA is the commit that release resolves to:
   `gh api repos/OWNER/REPO/commits/vX.Y.Z --jq .sha`.
3. Read the release notes for a permission change or a new credential use. A major bump gets the
   same review as a code change, not an auto-merge.
4. Prefer the SHA from a release tag; never paste a SHA from a PR comment or a fork.

**Monitoring.** `.github/workflows/scorecard.yml` runs OpenSSF Scorecard weekly, on branch
protection changes, and on every push to `main`, then uploads the SARIF report to the Security tab.
It publishes to the public Scorecard dataset only when `publish_results` is enabled, which needs a
public repository.

**Permissions.** Every workflow declares its own `permissions` block. Pull-request jobs get
`contents: read` and no repository secrets; the live GPU workflow takes its secrets only on `main`
runs, whether dispatched or scheduled.
