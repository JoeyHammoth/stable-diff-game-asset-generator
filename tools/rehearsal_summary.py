#!/usr/bin/env python3
"""Render the fake rehearsals as the CI job summary.

`tools/live_smoke.py --fake` writes one `profile-report.json` per profile; this turns them into the
Markdown table a reviewer reads on the job page without downloading the artifact, including
the checkpoint and LoRAs each report says it ran. It is a tool
rather than a heredoc in `ci.yml` so the escaping, the timings and the drift bullets are tested,
and it is written to keep working when the rehearsal it describes is the thing that failed: a
report that cannot be parsed is named in the summary instead of ending the step.

The expected set comes from `--expect` or from the shipped profile tree (`--expect-profiles`), so a
profile added to the repository cannot be left quietly unrehearsed, and a fake report whose
models disagree with `PROFILE_MODELS` fails the step instead of showing the wrong weights on
a green page, and so does a report filed under another profile's rehearsal directory,
because a mislabeled report would leave the profile it belongs to looking missing. A
report that says it failed fails the step too, so a red row cannot sit inside a green page, and
so does a second report claiming a profile another one already claimed. A report that
fails the contract `check_report` enforces is named and left out of the table instead of
rendered, and a report outside a `sdga-rehearsal-<profile>` directory fails the step,
because no directory there names the profile its row would claim. `--json` prints the
same rows as data (profile, models, result, steps, total seconds, drift), plus the
missing profiles and the problems that made the step red, keyed by kind, so a job can
assert a step count, a total, or a failure without parsing the table or the log, and
the default render stays the Markdown a reviewer reads. `--max-seconds` names a
profile whose rehearsal ran past a generous ceiling: a warning in the log, on the
job page, and in the JSON `slow` list, never a red step, because a shared runner
varies by seconds and a red job over a timing wobble teaches people to ignore red.
"""

from __future__ import annotations

import argparse
import glob
import json
import os
import sys
from collections.abc import Iterable, Mapping, Sequence
from pathlib import Path
from typing import Any

try:
    from tools.live_smoke import PROFILE_MODELS, SmokeError, check_report
except ImportError:  # `python tools/rehearsal_summary.py`: only `tools/` is on the path
    from live_smoke import PROFILE_MODELS, SmokeError, check_report

DEFAULT_PATTERN = "/tmp/sdga-rehearsal-*/profile-report.json"
DEFAULT_ARTIFACT = "fake-rehearsal-reports"
# `--fake --all` writes one directory per profile; the summary reads the profile back out
# of the path so a report cannot describe a run filed under another name.
PROFILE_DIR_PREFIX = "sdga-rehearsal-"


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
    return sorted(path for path in found if path.name == "profile-report.json" and path.is_file())


def profile_names(root: Path) -> list[str]:
    """Every shipped profile under `root`: a project directory is one with an `sdga.toml`."""
    if not root.is_dir():
        return []
    return sorted(path.name for path in root.iterdir() if (path / "sdga.toml").is_file())


def _cell(value: object) -> str:
    """A value that cannot break out of a table cell."""
    return str(value).replace("|", r"\|").replace("\n", " ")


def _models_cell(report: Mapping[str, Any]) -> str:
    """The weights a report says it ran; `check_report` guarantees the checkpoint is named."""
    models = report["models"]
    cell = f"`{_cell(models['checkpoint'])}`"
    loras = models.get("loras") or []
    if not loras:
        return cell
    return cell + " + " + ", ".join(f"`{_cell(lora)}`" for lora in loras)


def _seconds(steps: Sequence[Any]) -> float:
    total = sum(float(step.get("seconds") or 0) for step in steps if isinstance(step, dict))
    return round(total, 1)


def missing_profiles(paths: Iterable[Path], expected: Sequence[str]) -> list[str]:
    """Expected profiles whose report never arrived, in the order they were expected."""
    found: set[str] = set()
    for path in paths:
        try:
            report = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        if isinstance(report, dict):
            found.add(str(report.get("profile") or path.parent.name))
    return [profile for profile in expected if profile not in found]


def model_mismatches(paths: Iterable[Path]) -> list[str]:
    """Fake reports whose models are not the pair the registry names for their profile.

    A fake rehearsal writes the profile's placeholder filenames, so a report that names
    anything else means the registry row and the profile's `sdga.toml` have drifted apart.
    Live reports are skipped: they name whatever is installed on that machine.
    """
    problems: list[str] = []
    for path in paths:
        try:
            report = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        if not isinstance(report, dict) or not report.get("fake"):
            continue
        profile = str(report.get("profile") or path.parent.name)
        expected = PROFILE_MODELS.get(profile)
        if expected is None:
            continue
        models = report.get("models")
        if not isinstance(models, Mapping):
            continue
        checkpoint = models.get("checkpoint")
        loras = models.get("loras")
        if checkpoint != expected[0] or loras != [expected[1]]:
            problems.append(
                f"`{profile}` rehearsed {checkpoint!r} with {loras!r}, "
                f"not {expected[0]!r} with {[expected[1]]!r}"
            )
    return problems


def profile_mismatches(paths: Iterable[Path]) -> list[str]:
    """Reports whose `profile` is not the one their rehearsal directory names.

    CI uploads `<root>/sdga-rehearsal-<profile>/profile-report.json` as one tree, and the summary
    keys missing profiles and weights off the report's own field. A report that moved
    would make the directory it sits in look present while describing another run.
    """
    problems: list[str] = []
    for path in paths:
        directory = path.parent.name
        if not directory.startswith(PROFILE_DIR_PREFIX):
            continue
        expected = directory[len(PROFILE_DIR_PREFIX) :]
        try:
            report = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        if not isinstance(report, dict):
            continue
        profile = report.get("profile")
        if profile != expected:
            problems.append(
                f"`{path.as_posix()}` holds the report for `{profile}`, not `{expected}`"
            )
    return problems


def outside_rehearsal_dirs(paths: Iterable[Path]) -> list[str]:
    """Reports that do not sit in a `sdga-rehearsal-<profile>` directory, one line each.

    CI uploads one tree of `<root>/sdga-rehearsal-<profile>/profile-report.json`, and
    `profile_mismatches` can only compare a report with the directory it sits in. A report
    filed anywhere else claims a profile no directory names, so nothing contradicts it.
    """
    return [
        f"`{path.as_posix()}` is not inside a `{PROFILE_DIR_PREFIX}<profile>` directory"
        for path in paths
        if not path.parent.name.startswith(PROFILE_DIR_PREFIX)
    ]


def contract_problems(paths: Iterable[Path]) -> list[str]:
    """Reports that fail the shape `check_report` enforces, one line each.

    The summary stands in for the artifact, so a report that could never have been written
    in the promised shape is named rather than rendered: a missing step or an untimed one
    would leave a row whose totals a reader cannot trust.
    """
    problems: list[str] = []
    for path in paths:
        try:
            report = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        if not isinstance(report, dict):
            continue
        try:
            check_report(report)
        except SmokeError as exc:
            problems.append(f"`{path.as_posix()}`: {exc}")
    return problems


def duplicate_profiles(paths: Iterable[Path]) -> list[str]:
    """Profiles more than one report claims, one line each.

    `--expect` is satisfied by any report naming the profile, so a duplicate leaves the
    page with the same row twice while a profile that never reported can still look
    covered. The check is by claimed profile rather than by directory, because the same
    run can arrive twice under different paths.
    """
    claimed: dict[str, list[str]] = {}
    for path in paths:
        try:
            report = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        if not isinstance(report, dict):
            continue
        claimed.setdefault(str(report.get("profile") or path.parent.name), []).append(
            path.as_posix()
        )
    return [
        f"`{profile}` is claimed by {len(found)} reports: "
        + ", ".join(f"`{path}`" for path in found)
        for profile, found in claimed.items()
        if len(found) > 1
    ]


def failed_reports(paths: Iterable[Path]) -> list[str]:
    """Reports that say the rehearsal did not finish, in report order.

    A failing rehearsal still writes a report so the table can explain it, but the step
    has to be red: a failed profile must not leave a green job page with a red row.
    """
    failed: list[str] = []
    for path in paths:
        try:
            report = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        if isinstance(report, dict) and not report.get("ok"):
            failed.append(str(report.get("profile") or path.parent.name))
    return failed


def _missing_line(missing: Sequence[str]) -> str:
    names = ", ".join(f"`{profile}`" for profile in missing)
    return f"Missing rehearsal reports for {names}."


def report_rows(paths: Iterable[Path]) -> list[dict[str, Any]]:
    """The facts the table carries, as data, one object per report it would render.

    `--json` exists so a job can assert a profile's step count and total time without
    parsing the table, so a row holds the same values the table shows and a report the
    table leaves out is left out here too.
    """
    rows: list[dict[str, Any]] = []
    for path in paths:
        try:
            report = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        if not isinstance(report, dict):
            continue
        try:
            check_report(report)
        except SmokeError:
            continue
        steps = [
            {"step": step.get("step"), "seconds": step.get("seconds")}
            for step in report.get("steps") or []
            if isinstance(step, Mapping)
        ]
        rows.append(
            {
                "path": path.as_posix(),
                "profile": str(report.get("profile") or path.parent.name),
                "ok": bool(report.get("ok")),
                "error": report.get("error"),
                "models": report.get("models"),
                "steps": steps,
                "seconds": _seconds(report.get("steps") or []),
                "drift": report.get("drift") or [],
            }
        )
    return rows


def summary_problems(paths: Iterable[Path]) -> dict[str, list[str]]:
    """Everything that makes the step red, keyed by what it is about.

    The same lines `main` writes to stderr, kept grouped so a job can assert on a
    contract failure or a misfiled report from the `--json` document without scraping
    a log for a prefix that happens to still be spelled the same way.
    """
    paths = list(paths)
    return {
        "contract": contract_problems(paths),
        "outside": outside_rehearsal_dirs(paths),
        "models": model_mismatches(paths),
        "misfiled": profile_mismatches(paths),
        "duplicated": duplicate_profiles(paths),
        "failed": failed_reports(paths),
    }


def slow_profiles(rows: Iterable[Mapping[str, Any]], max_seconds: float | None = None) -> list[str]:
    """Profiles whose rehearsal total is over the budget, one line each.

    A warning rather than a problem: a red step is for a run that is wrong, and a shared
    runner moves by seconds. The caller passes the ceiling, so it is a deliberate choice
    rather than a number baked into the tool, and the same line reaches the log, the job
    page, and the `--json` document.
    """
    if not max_seconds:
        return []
    return [
        f"`{row['profile']}` took {row['seconds']}s, over the {max_seconds:g}s budget"
        for row in rows
        if float(row["seconds"]) > max_seconds
    ]


def summary_data(
    paths: Iterable[Path],
    *,
    expected: Sequence[str] = (),
    problems: Mapping[str, Sequence[str]] | None = None,
    max_seconds: float | None = None,
) -> dict[str, Any]:
    """The summary as data: the rows, the profiles that never reported, and the problems.

    Each row already carries its own drift rows; the problems are everything else the
    step is red about, so one document answers what ran, what is missing, and why. The
    `slow` list is the one thing here that does not redden the step, so it is kept apart
    from `problems` where a job can tell a warning from a failure.
    """
    paths = list(paths)
    if problems is None:
        problems = summary_problems(paths)
    rows = report_rows(paths)
    return {
        "schema": 1,
        "reports": rows,
        "missing": missing_profiles(paths, expected),
        "problems": {kind: list(lines) for kind, lines in problems.items()},
        "slow": slow_profiles(rows, max_seconds),
    }


def summarize(
    paths: Iterable[Path],
    *,
    env: Mapping[str, str] | None = None,
    expected: Sequence[str] = (),
    max_seconds: float | None = None,
) -> str:
    """The whole summary as Markdown. Never raises over a bad report."""
    paths = list(paths)
    missing = missing_profiles(paths, expected)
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
        try:
            check_report(report)
        except SmokeError as exc:
            # Its row would claim a run whose shape the writer itself refuses to produce.
            problems.append(f"- `{_cell(path)}` breaks the report contract: {_cell(exc)}")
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
        if missing:
            lines.append("")
            lines.append(_missing_line(missing))
        return "\n".join(lines).rstrip("\n") + "\n"

    lines.append("| Profile | Models | Result | Steps | Time |")
    lines.append("| --- | --- | --- | --- | --- |")
    for path, report in reports:
        profile = report.get("profile") or path.parent.name
        steps = report.get("steps") or []
        result = "ok" if report.get("ok") else f"failed: {_cell(report.get('error') or 'unknown')}"
        lines.append(
            f"| {_cell(profile)} | {_models_cell(report)} | {result} "
            f"| {len(steps)} | {_seconds(steps)}s |"
        )

    slow = slow_profiles(
        (
            {
                "profile": report.get("profile") or path.parent.name,
                "seconds": _seconds(report.get("steps") or []),
            }
            for path, report in reports
        ),
        max_seconds,
    )
    if slow:
        lines.append("")
        lines.extend(f"- {line}" for line in slow)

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
    if missing:
        lines.append("")
        lines.append(_missing_line(missing))
    return "\n".join(lines) + "\n"


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Render the fake rehearsal reports as Markdown.")
    parser.add_argument(
        "patterns",
        nargs="*",
        default=[DEFAULT_PATTERN],
        metavar="REPORT",
        help=f"report paths or globs (default: {DEFAULT_PATTERN})",
    )
    parser.add_argument(
        "--expect",
        action="append",
        default=[],
        metavar="PROFILE",
        help="a profile whose report must exist; a missing one fails the step",
    )
    parser.add_argument(
        "--expect-profiles",
        action="append",
        default=[],
        dest="expect_profiles",
        metavar="DIR",
        help="expect a report for every project under DIR (each subdirectory with an sdga.toml)",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="print the same rows and problems as JSON, for a job that asserts on them",
    )
    parser.add_argument(
        "--max-seconds",
        type=float,
        default=None,
        metavar="SECONDS",
        help="warn about a profile whose rehearsal totals more than this; never fails the step",
    )
    args = parser.parse_args(argv)
    if args.max_seconds is not None and args.max_seconds <= 0:
        parser.error("--max-seconds must be positive")

    expected = list(args.expect)
    for root in args.expect_profiles:
        expected.extend(profile_names(Path(root)))
    # `--expect baseline --expect-profiles profiles` must not ask for the same profile twice.
    expected = list(dict.fromkeys(expected))

    paths = report_paths(args.patterns or [DEFAULT_PATTERN])
    problems = summary_problems(paths)
    slow = slow_profiles(report_rows(paths), args.max_seconds)
    # The summary is written even when a profile is missing, so the job page explains the failure
    # the non-zero exit is about.
    if args.json:
        # The same facts a machine asserts on, replacing the Markdown rather than accompanying
        # it: a stdout that is half a table is worse than either document alone.
        document = summary_data(
            paths, expected=expected, problems=problems, max_seconds=args.max_seconds
        )
        print(json.dumps(document, indent=2, sort_keys=True))
    else:
        sys.stdout.write(
            summarize(paths, env=os.environ, expected=expected, max_seconds=args.max_seconds)
        )
    for line in problems["contract"]:
        print(f"report breaks the report contract: {line}", file=sys.stderr)
    for line in problems["outside"]:
        print(f"report sits outside a rehearsal directory: {line}", file=sys.stderr)
    for line in problems["models"]:
        print(f"models disagree with the registry: {line}", file=sys.stderr)
    for line in problems["misfiled"]:
        print(f"report is filed under another profile: {line}", file=sys.stderr)
    for line in problems["duplicated"]:
        print(f"more than one report claims a profile: {line}", file=sys.stderr)
    for profile in problems["failed"]:
        print(f"report says the rehearsal failed: {profile}", file=sys.stderr)
    for line in slow:
        print(f"rehearsal is slow: {line}", file=sys.stderr)
    missing = missing_profiles(paths, expected)
    if missing:
        print(f"missing rehearsal report(s): {', '.join(missing)}", file=sys.stderr)
    return 1 if missing or any(problems.values()) else 0


if __name__ == "__main__":
    raise SystemExit(main())
