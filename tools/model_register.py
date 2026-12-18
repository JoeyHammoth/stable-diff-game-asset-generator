#!/usr/bin/env python3
"""Validate and render the model/licence register.

The register is data because model terms change faster than code. This checker makes the
minimum claims that matter to a shipping game:

* every component has a source URL and an evidence level;
* a revenue-capped licence has a positive cap;
* status values are closed sets, so a typo cannot silently mark a model "recomended";
* ids are unique, so two rows cannot disagree about the same checkpoint;
* `obligations`, when present, are non-empty notices rather than a free-form comment.

It is deliberately not a legal analysis. It catches stale or contradictory records; a human
still reads the exact licence before shipping.
"""

from __future__ import annotations

import argparse
import re
import sys
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Any

import yaml

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_REGISTER = ROOT / "model-register.yaml"
DEFAULT_DOCS = ROOT / "docs" / "09-model-register.md"

SCHEMA = 1
ID_RE = re.compile(r"^[a-z0-9][a-z0-9-]*$")

CATEGORIES = frozenset({"image", "video", "audio", "tool"})
MODEL_USE = frozenset({"allowed", "prohibited", "capped", "research_only", "source_available"})
OUTPUT_USE = frozenset({"allowed", "prohibited", "capped", "unknown"})
TRAINING_USE = frozenset({"allowed", "prohibited", "restricted", "not_applicable", "unknown"})
EVIDENCE = frozenset({"primary", "secondary", "unverified"})
STATUS = frozenset({"recommended", "conditional", "legacy", "benchmark", "avoid"})

REQUIRED = {
    "id",
    "name",
    "category",
    "license",
    "model_use",
    "output_use",
    "training_use",
    "revenue_cap_usd",
    "source",
    "evidence",
    "status",
    "notes",
}

OPTIONAL = {"obligations"}

STATUS_ORDER = {
    name: index
    for index, name in enumerate(("recommended", "conditional", "legacy", "benchmark", "avoid"))
}


class RegisterError(ValueError):
    """A register that cannot be used as written."""


@dataclass(frozen=True)
class Component:
    id: str
    name: str
    category: str
    license: str
    model_use: str
    output_use: str
    training_use: str
    revenue_cap_usd: int | None
    source: str
    evidence: str
    status: str
    notes: str
    obligations: tuple[str, ...] = ()

    @property
    def cap_label(self) -> str:
        if self.revenue_cap_usd is None:
            return "—"
        return f"US${self.revenue_cap_usd:,}"


def _string(row: Mapping[str, Any], key: str, where: str) -> str:
    value = row.get(key)
    if not isinstance(value, str) or not value.strip():
        raise RegisterError(f"{where}: {key} must be a non-empty string")
    return value.strip()


def _choice(row: Mapping[str, Any], key: str, allowed: frozenset[str], where: str) -> str:
    value = _string(row, key, where)
    if value not in allowed:
        raise RegisterError(
            f"{where}: {key} must be one of {', '.join(sorted(allowed))}, got {value!r}"
        )
    return value


def load_register(path: Path) -> tuple[str, tuple[Component, ...]]:
    try:
        document = yaml.safe_load(path.read_text(encoding="utf-8"))
    except (OSError, yaml.YAMLError) as exc:
        raise RegisterError(f"cannot read {path}: {exc}") from None
    if not isinstance(document, Mapping):
        raise RegisterError("the register must be a mapping")

    schema = document.get("schema")
    if schema != SCHEMA:
        raise RegisterError(f"unsupported schema {schema!r}; this checker reads schema {SCHEMA}")
    updated = document.get("updated")
    if not isinstance(updated, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", updated):
        raise RegisterError("updated must be an ISO date (YYYY-MM-DD)")

    raw_components = document.get("components")
    if not isinstance(raw_components, list) or not raw_components:
        raise RegisterError("components must be a non-empty list")

    seen: set[str] = set()
    components: list[Component] = []
    for index, row in enumerate(raw_components, start=1):
        where = f"components[{index}]"
        if not isinstance(row, Mapping):
            raise RegisterError(f"{where} must be a mapping")
        unknown = sorted(set(row) - (REQUIRED | OPTIONAL))
        if unknown:
            raise RegisterError(f"{where}: unknown key(s): {', '.join(unknown)}")
        missing = sorted(REQUIRED - set(row))
        if missing:
            raise RegisterError(f"{where}: missing key(s): {', '.join(missing)}")

        component_id = _string(row, "id", where)
        if not ID_RE.match(component_id):
            raise RegisterError(f"{where}: id must be lower-case kebab-case, got {component_id!r}")
        if component_id in seen:
            raise RegisterError(f"{where}: duplicate id {component_id!r}")
        seen.add(component_id)

        model_use = _choice(row, "model_use", MODEL_USE, where)
        output_use = _choice(row, "output_use", OUTPUT_USE, where)
        training_use = _choice(row, "training_use", TRAINING_USE, where)
        cap = row["revenue_cap_usd"]
        if cap is not None and (isinstance(cap, bool) or not isinstance(cap, int) or cap <= 0):
            raise RegisterError(f"{where}: revenue_cap_usd must be a positive integer or null")
        if model_use == "capped" and cap is None:
            raise RegisterError(f"{where}: model_use is capped but revenue_cap_usd is null")
        if model_use != "capped" and cap is not None:
            raise RegisterError(f"{where}: a revenue cap requires model_use: capped")

        source = _string(row, "source", where)
        if not source.startswith("https://"):
            raise RegisterError(f"{where}: source must be an https:// URL")

        obligations = row.get("obligations", [])
        if not isinstance(obligations, list) or not all(
            isinstance(item, str) and item.strip() for item in obligations
        ):
            raise RegisterError(f"{where}: obligations must be a list of non-empty strings")

        components.append(
            Component(
                id=component_id,
                name=_string(row, "name", where),
                category=_choice(row, "category", CATEGORIES, where),
                license=_string(row, "license", where),
                model_use=model_use,
                output_use=output_use,
                training_use=training_use,
                revenue_cap_usd=cap,
                source=source,
                evidence=_choice(row, "evidence", EVIDENCE, where),
                status=_choice(row, "status", STATUS, where),
                notes=_string(row, "notes", where),
                obligations=tuple(item.strip() for item in obligations),
            )
        )

    components.sort(key=lambda item: (item.category, STATUS_ORDER[item.status], item.name.lower()))
    return updated, tuple(components)


def _cell(value: str) -> str:
    return value.replace("|", "\\|").replace("\n", " ")


def render_markdown(updated: str, components: Sequence[Component]) -> str:
    lines = [
        "# Model and Tool Register",
        "",
        "> Generated from [`model-register.yaml`](https://github.com/JoeyHammoth/"
        "stable-diff-game-asset-generator/blob/main/model-register.yaml). Do not edit this page "
        "by hand: run `python tools/model_register.py render`.",
        "",
        f"Register date: **{updated}**. This is a licence inventory, not legal advice.",
        "",
        "## Freshness policy",
        "",
        "Pull requests check that `updated` is no more than **90 days** old. A monthly scheduled",
        "workflow checks a **120-day** limit and opens or updates one review issue, assigned to",
        "the repository owner, when the register is stale. The check never edits a licence fact; a",
        "human re-reads the source,",
        "updates the row and `updated`, then regenerates this page. See",
        "[Register freshness](11-licensing-enforcement.md#register-freshness).",
        "",
        "## How to read it",
        "",
        "| Field | Meaning |",
        "|---|---|",
        "| **Model use** | Whether the weights/model may be used in a commercial product. |",
        "| **Outputs** | Whether generated assets may be shipped. This can differ "
        "from model use. |",
        "| **Training** | Whether the component may be used to train or fine-tune a model. |",
        "| **Cap** | Maximum trailing annual revenue for the community licence, when one exists. |",
        "| **Evidence** | `primary` = owner repository/licence; `secondary` = reputable report; "
        "`unverified` = treat as a research lead. |",
        "| **Obligations** | Attribution or notice text the licence requires when the model "
        "itself is redistributed, not when only generated images are shipped. |",
        "",
        "A permissive LoRA does **not** make a non-commercial base model commercial. Check the "
        "base checkpoint, every adapter, and the training-data provenance separately.",
        "",
        "## Register",
        "",
        "| Component | Category | Licence | Model use | Outputs | Training | "
        "Cap | Evidence | Status |",
        "|---|---|---|---|---|---|---:|---|---|",
    ]
    for item in components:
        lines.append(
            "| "
            + " | ".join(
                [
                    f"[{_cell(item.name)}]({item.source})",
                    item.category,
                    _cell(item.license),
                    item.model_use,
                    item.output_use,
                    item.training_use,
                    item.cap_label,
                    item.evidence,
                    item.status,
                ]
            )
            + " |"
        )

    lines.extend(["", "## Operational notes", ""])
    for item in components:
        lines.extend([f"### {item.name}", "", item.notes, ""])

    with_obligations = [item for item in components if item.obligations]
    if with_obligations:
        lines.extend(
            [
                "## Redistribution obligations",
                "",
                "These apply when the model or an adaptation of it is redistributed. Shipping only "
                "generated images does not trigger them. A pack copies the resolved rows into its "
                "own `LICENSES.md`.",
                "",
            ]
        )
        for item in with_obligations:
            lines.extend([f"### {item.name}", ""])
            lines.extend(f"- {obligation}" for obligation in item.obligations)
            lines.append("")

    lines.extend(
        [
            "## Current project position",
            "",
            "- The **verified baseline** is SD 1.5 with a pixel-art LoRA. That is what the live "
            "GPU smoke test exercises today.",
            "- **FLUX.2 klein 4B + a compatible LoRA** is the preferred commercially clean "
            "modernisation target. A checked-in live-smoke profile and runner guide exist, "
            "but this project cannot claim support until a real GPU run is attached.",
            "- **RD Flow 64** is an anchor-sprite option for non-commercial work only.",
            "- **MusicGen** remains available as a prototype bed backend. Its weights are "
            "non-commercial, so it must not produce a shipped soundtrack.",
            "- New model families become supported by adding a recipe and a live evaluation, "
            "not by adding a row to this table.",
            "",
        ]
    )
    # `$` starts inline math on the docs site and on GitHub, so a money cap in the
    # generated Markdown is escaped; plain-text LICENSES.md keeps the unescaped label.
    return "\n".join(lines).replace("US$", "US\\$")


def check(
    register: Path,
    docs: Path | None = None,
    *,
    max_age_days: int | None = None,
    today: date | None = None,
) -> tuple[str, tuple[Component, ...]]:
    """Validate the register, optionally fail when its review date is too old.

    Freshness is a human-review prompt, not a licence change: the only outcome is a clear
    failure that names the register and the re-check checklist. `today` is injectable so the
    policy has deterministic tests.
    """
    updated, components = load_register(register)
    if max_age_days is not None:
        if max_age_days < 0:
            raise RegisterError("max age must be zero or more days")
        current = today or date.today()
        reviewed = date.fromisoformat(updated)
        age = (current - reviewed).days
        if age < 0:
            raise RegisterError(
                f"register review date {updated} is in the future; "
                "use the date the sources were actually checked"
            )
        if age > max_age_days:
            raise RegisterError(
                f"register is stale: reviewed {updated}, {age} days old, "
                f"maximum {max_age_days}. Re-read the primary sources for caps, output "
                "rights, and training bans, then update `updated` and regenerate the docs"
            )
    if docs is not None:
        expected = render_markdown(updated, components)
        try:
            actual = docs.read_text(encoding="utf-8")
        except OSError as exc:
            raise RegisterError(f"cannot read {docs}: {exc}") from None
        if actual != expected:
            raise RegisterError(
                f"{docs} is out of date; run `python tools/model_register.py render`"
            )
    return updated, components


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--register", type=Path, default=DEFAULT_REGISTER)
    sub = parser.add_subparsers(dest="command", required=True)
    check_parser = sub.add_parser("check", help="validate the register and optionally the docs")
    check_parser.add_argument("--docs", type=Path)
    check_parser.add_argument(
        "--max-age-days",
        type=int,
        default=None,
        metavar="DAYS",
        help="fail when `updated` is older than this many days",
    )
    render_parser = sub.add_parser("render", help="write the Markdown register")
    render_parser.add_argument("--docs", type=Path, default=DEFAULT_DOCS)
    args = parser.parse_args(argv)

    try:
        if args.command == "check":
            updated, components = check(
                args.register,
                args.docs,
                max_age_days=args.max_age_days,
            )
            suffix = ""
            if args.max_age_days is not None:
                age = (date.today() - date.fromisoformat(updated)).days
                suffix = f" ({age} day(s) old, max {args.max_age_days})"
            print(f"ok: {len(components)} component(s), updated {updated}{suffix}")
            return 0
        updated, components = load_register(args.register)
        args.docs.write_text(render_markdown(updated, components), encoding="utf-8")
        print(f"wrote {args.docs} ({len(components)} component(s))")
        return 0
    except RegisterError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
