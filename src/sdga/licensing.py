"""Runtime licence enforcement (docs/11-licensing-enforcement.md).

The register is data, but data that is consulted before a pack is created. This module
resolves the configured primary model (a checkpoint, or a file a custom node loads) and the
adapters to register components, applies the project's shipping posture, and returns the
facts, including any redistribution obligations, that `LICENSES.md` and `pack.json` record.

Two rules are deliberate:

* an unknown filename is an error, not a guess; the remedy names the alias table;
* a prototype pack is allowed to use restricted weights, but it is always marked
  non-shippable, so "it rendered" never becomes "it can ship".
"""

from __future__ import annotations

import json
import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Any

import yaml

from .errors import ConfigError, SdgaError

if TYPE_CHECKING:
    from .config import Config

SCHEMA = 1
MODES = frozenset({"commercial", "prototype"})
CATEGORIES = frozenset({"image", "video", "audio", "tool"})
MODEL_USE = frozenset({"allowed", "prohibited", "capped", "research_only", "source_available"})
OUTPUT_USE = frozenset({"allowed", "prohibited", "capped", "unknown"})
TRAINING_USE = frozenset({"allowed", "prohibited", "restricted", "not_applicable", "unknown"})
EVIDENCE = frozenset({"primary", "secondary", "unverified"})
STATUS = frozenset({"recommended", "conditional", "legacy", "benchmark", "avoid"})

ID_RE = re.compile(r"^[a-z0-9][a-z0-9-]*$")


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
    # Attribution or notice text the licence requires when the model itself is redistributed.
    # Empty for most rows: generated images rarely carry a notice obligation.
    obligations: tuple[str, ...] = ()

    @property
    def cap_label(self) -> str:
        return "—" if self.revenue_cap_usd is None else f"US${self.revenue_cap_usd:,}"


@dataclass(frozen=True)
class ResolvedComponent:
    role: str
    requested: str
    component: Component

    def to_dict(self) -> dict[str, Any]:
        item = self.component
        return {
            "role": self.role,
            "requested": self.requested,
            "id": item.id,
            "name": item.name,
            "license": item.license,
            "model_use": item.model_use,
            "output_use": item.output_use,
            "training_use": item.training_use,
            "revenue_cap_usd": item.revenue_cap_usd,
            "source": item.source,
            "evidence": item.evidence,
            "status": item.status,
            "obligations": list(item.obligations),
        }


@dataclass(frozen=True)
class LicenseReport:
    register: str
    mode: str
    revenue_usd: int
    shippable: bool
    components: tuple[ResolvedComponent, ...]
    warnings: tuple[str, ...] = ()

    def to_dict(self) -> dict[str, Any]:
        return {
            "register": self.register,
            "mode": self.mode,
            "revenue_usd": self.revenue_usd,
            "shippable": self.shippable,
            "components": [item.to_dict() for item in self.components],
            "warnings": list(self.warnings),
        }

    @classmethod
    def from_dict(cls, payload: Mapping[str, Any]) -> LicenseReport:
        """Rebuild a report recorded in `pack.json`, rejecting a malformed block.

        `validate` re-renders the licensing section from this and compares it with the
        shipped `LICENSES.md`. A pack does not record `category` or `notes`, so the rebuilt
        `Component` leaves them empty; neither is rendered in `LICENSES.md`.
        """

        if not isinstance(payload, Mapping):
            raise LicenseError("licensing must be a mapping")

        def require(key: str, kind: type) -> Any:
            value = payload.get(key)
            if kind is int and isinstance(value, bool):
                raise LicenseError(f"licensing: {key} must be {kind.__name__}")
            if not isinstance(value, kind):
                raise LicenseError(f"licensing: {key} is missing or not {kind.__name__}")
            return value

        register = require("register", str)
        mode = require("mode", str)
        if mode not in MODES:
            raise LicenseError(f"licensing: mode must be one of {', '.join(sorted(MODES))}")
        revenue = require("revenue_usd", int)
        shippable = require("shippable", bool)
        rows = require("components", list)
        if not rows:
            raise LicenseError("licensing: components must be a non-empty list")
        warnings = payload.get("warnings", [])
        if not isinstance(warnings, list) or not all(isinstance(item, str) for item in warnings):
            raise LicenseError("licensing: warnings must be a list of strings")

        components: list[ResolvedComponent] = []
        for index, row in enumerate(rows, start=1):
            where = f"licensing.components[{index}]"
            if not isinstance(row, Mapping):
                raise LicenseError(f"{where} must be a mapping")
            cap = row.get("revenue_cap_usd")
            if cap is not None and (isinstance(cap, bool) or not isinstance(cap, int)):
                raise LicenseError(f"{where}: revenue_cap_usd must be an integer or null")
            components.append(
                ResolvedComponent(
                    role=_string(row, "role", where),
                    requested=_string(row, "requested", where),
                    component=Component(
                        id=_string(row, "id", where),
                        name=_string(row, "name", where),
                        category="",
                        license=_string(row, "license", where),
                        model_use=_string(row, "model_use", where),
                        output_use=_string(row, "output_use", where),
                        training_use=_string(row, "training_use", where),
                        revenue_cap_usd=cap,
                        source=_string(row, "source", where),
                        evidence=_string(row, "evidence", where),
                        status=_string(row, "status", where),
                        notes="",
                        obligations=_obligations(row, where),
                    ),
                )
            )
        return cls(
            register=register,
            mode=mode,
            revenue_usd=revenue,
            shippable=shippable,
            components=tuple(components),
            warnings=tuple(warnings),
        )


def read_pack_report(root: Path, pack: str | Path) -> LicenseReport:
    """Read the licensing block a published pack recorded, without the project's register.

    A recipient of a pack has the pack, not the project: this is how they read the facts
    that decided `shippable` without reproducing the author's policy or trusting prose.
    """
    path = Path(pack)
    if not path.is_absolute() and not (path / "pack.json").is_file():
        path = root / path
    manifest = path / "pack.json"
    if not manifest.is_file():
        raise SdgaError(
            f"no pack.json in {path}",
            remedy="pass the directory `sdga publish` wrote, e.g. packs/mygame-2026-12-07-01",
        )
    try:
        document = json.loads(manifest.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise SdgaError(
            f"cannot read {manifest.as_posix()}: {exc}", remedy="re-publish the pack"
        ) from None
    if not isinstance(document, Mapping):
        raise SdgaError(f"{manifest.as_posix()} is not a JSON object", remedy="re-publish the pack")
    stored = document.get("licensing")
    if stored is None:
        raise SdgaError(
            "this pack records no licensing block",
            location=manifest.as_posix(),
            remedy=(
                "the project had no [licensing] policy when it was published; re-publish "
                "with one, or read the project policy instead"
            ),
        )
    return LicenseReport.from_dict(stored)


class LicenseError(SdgaError):
    """A policy decision that blocks this run."""

    exit_code = 4


def _string(row: Mapping[str, Any], key: str, where: str) -> str:
    value = row.get(key)
    if not isinstance(value, str) or not value.strip():
        raise LicenseError(f"{where}: {key} must be a non-empty string")
    return value.strip()


def _obligations(row: Mapping[str, Any], where: str) -> tuple[str, ...]:
    value = row.get("obligations", [])
    if not isinstance(value, list) or not all(
        isinstance(item, str) and item.strip() for item in value
    ):
        raise LicenseError(f"{where}: obligations must be a list of non-empty strings")
    return tuple(item.strip() for item in value)


def _choice(row: Mapping[str, Any], key: str, allowed: frozenset[str], where: str) -> str:
    value = _string(row, key, where)
    if value not in allowed:
        raise LicenseError(
            f"{where}: {key} must be one of {', '.join(sorted(allowed))}, got {value!r}"
        )
    return value


def load_register(path: Path) -> tuple[str, tuple[Component, ...]]:
    """Load the subset of the register the runtime needs, with the same schema rules."""
    try:
        document = yaml.safe_load(path.read_text(encoding="utf-8"))
    except (OSError, yaml.YAMLError) as exc:
        raise LicenseError(
            f"cannot read licence register {path.name}: {exc}",
            location=path.as_posix(),
            remedy="pass a project-relative [licensing] register path",
        ) from None
    if not isinstance(document, Mapping):
        raise LicenseError("the licence register must be a mapping", location=path.as_posix())

    schema = document.get("schema")
    if schema != SCHEMA:
        raise LicenseError(
            f"unsupported licence register schema {schema!r}; this build reads {SCHEMA}",
            location=path.as_posix(),
        )
    updated = document.get("updated")
    if not isinstance(updated, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", updated):
        raise LicenseError("licence register updated must be YYYY-MM-DD", location=path.as_posix())

    rows = document.get("components")
    if not isinstance(rows, list) or not rows:
        raise LicenseError("licence register components must be a non-empty list")

    seen: set[str] = set()
    components: list[Component] = []
    for index, row in enumerate(rows, start=1):
        where = f"components[{index}]"
        if not isinstance(row, Mapping):
            raise LicenseError(f"{where} must be a mapping", location=path.as_posix())
        component_id = _string(row, "id", where)
        if not ID_RE.match(component_id):
            raise LicenseError(f"{where}: id must be lower-case kebab-case")
        if component_id in seen:
            raise LicenseError(f"{where}: duplicate id {component_id!r}")
        seen.add(component_id)

        model_use = _choice(row, "model_use", MODEL_USE, where)
        output_use = _choice(row, "output_use", OUTPUT_USE, where)
        training_use = _choice(row, "training_use", TRAINING_USE, where)
        cap = row.get("revenue_cap_usd")
        if cap is not None and (isinstance(cap, bool) or not isinstance(cap, int) or cap <= 0):
            raise LicenseError(f"{where}: revenue_cap_usd must be a positive integer or null")
        if model_use == "capped" and cap is None:
            raise LicenseError(f"{where}: a capped model needs revenue_cap_usd")
        if model_use != "capped" and cap is not None:
            raise LicenseError(f"{where}: a revenue cap requires model_use: capped")

        source = _string(row, "source", where)
        if not source.startswith("https://"):
            raise LicenseError(f"{where}: source must be an https:// URL")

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
                obligations=_obligations(row, where),
            )
        )
    return updated, tuple(components)


def _normalise(value: str) -> str:
    return re.sub(r"[^a-z0-9]", "", Path(value).stem.lower())


def _resolve_one(
    requested: str,
    components: Sequence[Component],
    aliases: Mapping[str, str],
    *,
    role: str,
    register: Path,
) -> ResolvedComponent:
    by_id = {item.id: item for item in components}
    alias_id = aliases.get(requested)
    if alias_id is not None:
        try:
            return ResolvedComponent(role, requested, by_id[alias_id])
        except KeyError:
            raise LicenseError(
                f"[licensing.aliases] maps {requested!r} to unknown component {alias_id!r}",
                location=register.as_posix(),
                remedy="use a component id from the register",
            ) from None

    for item in components:
        if requested == item.id or requested == item.name:
            return ResolvedComponent(role, requested, item)

    wanted = _normalise(requested)
    fuzzy = [
        item
        for item in components
        if _normalise(item.id) == wanted or _normalise(item.name) == wanted
    ]
    if len(fuzzy) == 1:
        return ResolvedComponent(role, requested, fuzzy[0])

    raise LicenseError(
        f"{role} {requested!r} is not in the licence register",
        location=register.as_posix(),
        remedy=(
            "map the installed filename explicitly under [licensing.aliases], "
            f"or add the component to {register.as_posix()}"
        ),
    )


def _commercial_ok(component: Component, revenue_usd: int) -> bool:
    if component.model_use not in {"allowed", "capped"}:
        return False
    if component.output_use not in {"allowed", "capped"}:
        return False
    if component.model_use == "capped" or component.output_use == "capped":
        return component.revenue_cap_usd is not None and revenue_usd <= component.revenue_cap_usd
    return True


def _failure_detail(component: Component, revenue_usd: int) -> str:
    if component.model_use == "capped" or component.output_use == "capped":
        return (
            f"{component.name}: {component.license} has a cap of {component.cap_label}; "
            f"declared revenue is US${revenue_usd:,}"
        )
    return f"{component.name}: {component.license} does not permit commercial output"


def evaluate(config: Config, *, mode: str | None = None) -> LicenseReport:
    """Resolve the configured model facts and decide whether this pack may ship."""
    policy = config.licensing
    if policy is None:
        raise LicenseError(
            "no [licensing] policy is configured",
            remedy="add [licensing] with register and mode to sdga.toml",
        )
    chosen_mode = mode or policy.mode
    if chosen_mode not in MODES:
        raise ConfigError(
            f"unknown licensing mode {chosen_mode!r}",
            remedy="use 'commercial' or 'prototype'",
        )

    register_path = config.root / policy.register
    updated, components = load_register(register_path)
    del updated
    external = config.style.external_model
    resolved = [
        _resolve_one(
            external.file if external is not None else config.style.checkpoint,
            components,
            policy.aliases,
            role="model" if external is not None else "checkpoint",
            register=register_path,
        )
    ]
    resolved.extend(
        _resolve_one(
            lora.name,
            components,
            policy.aliases,
            role=f"lora:{index}",
            register=register_path,
        )
        for index, lora in enumerate(config.style.loras, start=1)
    )

    failures = [item for item in resolved if not _commercial_ok(item.component, policy.revenue_usd)]
    if failures and chosen_mode == "commercial":
        detail = "; ".join(_failure_detail(item.component, policy.revenue_usd) for item in failures)
        raise LicenseError(
            f"commercial pack refused: {detail}",
            location=register_path.as_posix(),
            remedy=(
                "choose a compatible component, raise the declared revenue only if it is "
                "accurate, or publish with --prototype and mark the pack non-shippable"
            ),
        )

    warnings: list[str] = []
    if chosen_mode == "prototype":
        warnings.append("prototype mode: this pack is non-shippable")
    for item in resolved:
        if item.component.evidence != "primary":
            warnings.append(
                f"{item.component.name}: evidence is {item.component.evidence}; "
                "re-read the exact licence before shipping"
            )
        if item.component.status in {"benchmark", "avoid"}:
            warnings.append(f"{item.component.name}: register status is {item.component.status}")

    shippable = chosen_mode == "commercial" and not failures
    return LicenseReport(
        register=policy.register,
        mode=chosen_mode,
        revenue_usd=policy.revenue_usd,
        shippable=shippable,
        components=tuple(resolved),
        warnings=tuple(dict.fromkeys(warnings)),
    )


def render_section(report: LicenseReport) -> list[str]:
    """The `LICENSES.md` section: one row per model/adapter with the facts that matter."""
    lines = [
        "## Licensing decision",
        "",
        f"- Register: `{report.register}`",
        f"- Mode: **{report.mode}**",
        f"- Declared trailing annual revenue: **US${report.revenue_usd:,}**",
        f"- Shippable: **{'yes' if report.shippable else 'no'}**",
        "",
        "| Role | Installed file | Component | Register id | Licence | Cap | Output | "
        "Evidence | Source |",
        "|---|---|---|---|---|---|---:|---|---|",
    ]
    for item in report.components:
        row = item.component
        lines.append(
            "| "
            + " | ".join(
                [
                    item.role,
                    f"`{item.requested}`",
                    row.name.replace("|", "\\|"),
                    row.id,
                    row.license.replace("|", "\\|"),
                    row.cap_label,
                    row.output_use,
                    row.evidence,
                    row.source,
                ]
            )
            + " |"
        )
    if report.warnings:
        lines.extend(["", "Warnings:", ""])
        lines.extend(f"- {warning}" for warning in report.warnings)
    obligations = [
        (item, obligation)
        for item in report.components
        for obligation in item.component.obligations
    ]
    if obligations:
        lines.extend(
            [
                "",
                "Obligations recorded for these components (they apply when the model or an "
                "adaptation of it is redistributed, not to generated images alone):",
                "",
            ]
        )
        lines.extend(
            f"- **{item.component.name}**: {obligation}" for item, obligation in obligations
        )
    lines.extend(
        [
            "",
            "This table is a policy record, not legal advice. Re-read the linked licence "
            "before a commercial release.",
            "",
        ]
    )
    return lines


__all__ = [
    "Component",
    "LicenseError",
    "LicenseReport",
    "ResolvedComponent",
    "evaluate",
    "load_register",
    "read_pack_report",
    "render_section",
]
