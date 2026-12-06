#!/usr/bin/env python3
"""Fail a stale licence register and maintain one human-review issue.

The scheduled workflow must not edit licence facts. This command only turns the checker's
failure into a review issue: it creates one when none is open, or re-assigns and comments on the
existing issue. `gh` execution is injectable so the create/reuse paths have deterministic tests.
"""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
from collections.abc import Callable, Sequence
from pathlib import Path

from tools.model_register import DEFAULT_REGISTER, RegisterError, check

TITLE = "Licence register review (stale)"
SEARCH = 'in:title "Licence register review"'
Runner = Callable[..., subprocess.CompletedProcess[str]]


class ReviewError(RuntimeError):
    """The review issue could not be created or updated."""


def build_body(error: str) -> str:
    """Build the checklist posted to the review issue."""
    return (
        "The scheduled licence-register freshness check failed.\n\n"
        "```\n"
        f"{error.strip()}\n"
        "```\n\n"
        "This is a review prompt, not a licence decision. Do not edit a licence row from this\n"
        "workflow.\n\n"
        "## Review checklist\n\n"
        "- [ ] Re-read the primary source URL for every row marked `primary` or `secondary`.\n"
        "- [ ] Re-check revenue caps, output rights, and training bans for each candidate.\n"
        "- [ ] Add or update the exact source URL and evidence level; do not downgrade evidence\n"
        "      without a reason.\n"
        '- [ ] Update `updated: "YYYY-MM-DD"` only after the review.\n'
        "- [ ] Run `python tools/model_register.py render` and commit the generated page.\n"
        "- [ ] Run `python tools/model_register.py check --max-age-days 90`.\n"
        "- [ ] Record any material change in the changelog or a decision record.\n\n"
        "Policy: [docs/11-licensing-enforcement.md]"
        "(https://github.com/JoeyHammoth/stable-diff-game-asset-generator/blob/main/"
        "docs/11-licensing-enforcement.md#register-freshness)\n"
    )


def _gh(args: Sequence[str], runner: Runner) -> str:
    command = ["gh", *args]
    try:
        completed = runner(command, check=False, text=True, capture_output=True)
    except OSError as exc:
        raise ReviewError(f"cannot run gh: {exc}") from None
    if completed.returncode != 0:
        detail = (completed.stderr or completed.stdout or "").strip()
        raise ReviewError(
            f"gh {' '.join(args[:2])} failed with exit {completed.returncode}: "
            f"{detail or 'no output'}"
        )
    return completed.stdout.strip()


def ensure_review_issue(error: str, assignee: str, *, runner: Runner) -> str:
    """Create the review issue, or update the open one and re-assert its assignee."""
    existing = _gh(
        [
            "issue",
            "list",
            "--state",
            "open",
            "--search",
            SEARCH,
            "--json",
            "number",
            "--jq",
            ".[0].number // empty",
        ],
        runner,
    )
    body = build_body(error)
    if existing:
        if not existing.isdigit():
            raise ReviewError(f"unexpected issue number from gh: {existing!r}")
        _gh(["issue", "edit", existing, "--add-assignee", assignee], runner)
        _gh(["issue", "comment", existing, "--body", body], runner)
        return f"updated review issue #{existing} (assigned to {assignee})"

    _gh(
        [
            "issue",
            "create",
            "--title",
            TITLE,
            "--body",
            body,
            "--assignee",
            assignee,
            "--label",
            "area: licensing",
            "--label",
            "phase:modernization",
        ],
        runner,
    )
    return f"created review issue (assigned to {assignee})"


def main(argv: Sequence[str] | None = None, *, runner: Runner | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--register", type=Path, default=DEFAULT_REGISTER)
    sub = parser.add_subparsers(dest="command", required=True)
    check_parser = sub.add_parser("check", help="check freshness and maintain the review issue")
    check_parser.add_argument("--docs", type=Path)
    check_parser.add_argument(
        "--max-age-days",
        type=int,
        default=120,
        metavar="DAYS",
        help="fail when `updated` is older than this many days (default: 120)",
    )
    check_parser.add_argument(
        "--assignee",
        default=None,
        help="GitHub login to assign; defaults to REVIEW_ASSIGNEE or GITHUB_REPOSITORY_OWNER",
    )
    check_parser.add_argument(
        "--dry-run",
        action="store_true",
        help="print the failure and checklist without calling gh",
    )
    args = parser.parse_args(argv)
    execute: Runner = runner or subprocess.run

    try:
        updated, components = check(
            args.register,
            args.docs,
            max_age_days=args.max_age_days,
        )
    except RegisterError as exc:
        error = str(exc)
        if args.dry_run:
            print(build_body(error))
            return 1

        assignee = (
            args.assignee
            or os.environ.get("REVIEW_ASSIGNEE")
            or os.environ.get("GITHUB_REPOSITORY_OWNER")
        )
        if not assignee:
            print(
                "error: no assignee; pass --assignee or set REVIEW_ASSIGNEE",
                file=sys.stderr,
            )
            return 2
        try:
            print(ensure_review_issue(error, assignee, runner=execute))
        except ReviewError as gh_error:
            print(f"error: {gh_error}", file=sys.stderr)
            return 2
        return 1

    print(f"ok: {len(components)} component(s), updated {updated}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
