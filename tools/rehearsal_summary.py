#!/usr/bin/env python3
"""Render the fake rehearsals as the CI job summary.

`tools/live_smoke.py --fake` writes one `report.json` per profile; this turns them into the
Markdown table a reviewer reads on the job page without downloading the artifact. It is a tool
rather than a heredoc in `ci.yml` so the escaping, the timings and the drift bullets are tested,
and it is written to keep working when the rehearsal it describes is the thing that failed: a
report that cannot be parsed is named in the summary instead of ending the step.
"""

from __future__ import annotations

import glob
import json
import os
import sys
from collections.abc import Iterable, Mapping, Sequence
from pathlib import Path
from typing import Any

DEFAULT_PATTERN = "/tmp/sdga-rehearsal-*/report.json"
DEFAULT_ARTIFACT = "fake-rehearsal-reports"


def context_line(env: Mapping[str, str]) -> str | None:
    """Which commit and run this summary is about, when it is rendered inside Actions.

    Outside Actions there is no run to link to, so the line is omitted rather than faked.
    """
    server = env.get("GITHUB_SERVER_URL")
    repo = env.get("GITHUB_REPOSITORY")
    run_id = env.get("GITHUB_RUN_ID")
    if not (server and repo and run_id):
        return None
    parts: list[str] = []
    sha = env.get("GITHUB_SHA")
    ref = env.get("GITHUB_REF_NAME")
    if sha:
        parts.append(f"`{sha[:7]}`" + (f" on `{ref}`" if ref else ""))
    event = env.get("GITHUB_EVENT_NAME")
    if event:
        parts.append(event)
    parts.append(f"[run {run_id}]({server}/{repo}/actions/runs/{run_id})")
    parts.append(f"artifact `{DEFAULT_ARTIFACT}`")
    # An HTML entity, not a literal dot: this is written to whatever encoding the runner uses,
    # and a mojibake bullet on the job page is worse than ASCII in the source.
    return " &middot; ".join(parts)


def report_paths(patterns: Sequence[str]) -> list[Path]:
    """Every report named or matched by the given patterns, deduplicated and in a stable order."""
    found = {Path(match) for pattern in patterns for match in glob.glob(pattern)}
    return sorted(path for path in found if path.name == "report.json" and path.is_file())


def _cell(value: object) -> str:
    """A value that cannot break out of a table cell."""
    return str(value).replace("|", r"\|").replace("\n", " ")


def _seconds(steps: Sequence[Any]) -> float:
    total = sum(float(step.get("seconds") or 0) for step in steps if isinstance(step, dict))
    return round(total, 1)


def summarize(paths: Iterable[Path], *, env: Mapping[str, str] | None = None) -> str:
    """The whole summary as Markdown. Never raises over a bad report."""
    problems: list[str] = []
    reports: list[tuple[Path, dict[str, Any]]] = []
    for path in paths:
        try:
            report = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            problems.append(f"- `{_cell(path)}` could not be read: {_cell(exc)}")
            continue
        if not isinstance(report, dict):
            problems.append(f"- `{_cell(path)}` is not a report object")
            continue
        reports.append((path, report))

    lines = ["## Fake rehearsals", ""]
    context = context_line(env or {})
    if context:
        lines.extend([context, ""])
    if problems:
        lines.extend(problems)
        lines.append("")
    if not reports:
        if not problems:
            lines.append("No rehearsal report was written.")
        return "\n".join(lines).rstrip("\n") + "\n"

    lines.append("| Profile | Result | Steps | Time |")
    lines.append("| --- | --- | --- | --- |")
    for path, report in reports:
        profile = report.get("profile") or path.parent.name
        steps = report.get("steps") or []
        result = "ok" if report.get("ok") else f"failed: {_cell(report.get('error') or 'unknown')}"
        lines.append(f"| {_cell(profile)} | {result} | {len(steps)} | {_seconds(steps)}s |")

    for path, report in reports:
        name = report.get("profile") or path.parent.name
        steps = report.get("steps") or []
        if steps:
            lines.append("")
            lines.append(f"### {name} steps")
            lines.append("")
            lines.append("| Step | Seconds |")
            lines.append("| --- | --- |")
            for step in steps:
                lines.append(f"| {_cell(step.get('step', '?'))} | {step.get('seconds', 'n/a')} |")
        for row in report.get("drift") or []:
            lines.append("")
            lines.append(
                f"- drift `{row['asset']}/{row['gate']}`: "
                f"expected {row['expected']}, got {row['got']}"
            )
    return "\n".join(lines) + "\n"


def main(argv: Sequence[str] | None = None) -> int:
    patterns = list(sys.argv[1:] if argv is None else argv) or [DEFAULT_PATTERN]
    sys.stdout.write(summarize(report_paths(patterns), env=os.environ))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
