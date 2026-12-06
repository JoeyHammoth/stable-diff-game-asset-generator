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
