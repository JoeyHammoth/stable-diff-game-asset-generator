"""`tools/gates.py` itself: the script CI runs for the P3-P6 gates.

Each gate writes runs, packs, and cache entries into the project it runs on. Running them against
the checkout would make the test depend on, and disturb, whatever a developer's `examples/` already
holds, so a copy is the project under test and the checkout stays as it was.
"""

from __future__ import annotations

import shutil
from pathlib import Path

import pytest

from tools import gates


def _example_copy(tmp_path: Path) -> Path:
    """`examples/` without generated directories, so the copy starts from a known state."""
    return shutil.copytree(
        gates.EXAMPLES,
        tmp_path / "examples",
        ignore=shutil.ignore_patterns("runs", "packs", ".sdga"),
    )


def test_the_helpers_target_the_project_they_are_given(tmp_path: Path):
    project = _example_copy(tmp_path)

    gates.sdga("run", "--asset", "terrain/moss_stone", project=project)

    record = gates._run_record(project)
    assert record["status"] == "complete"
    assert record["jobs"], record
    assert (project / "runs").is_dir()


@pytest.mark.slow
# A real publish, gc dry run, and byte edit, so the gate is exercised as CI runs it.
def test_the_p6_gate_passes_on_a_fresh_copy_of_the_examples(tmp_path: Path):
    project = _example_copy(tmp_path)
    # P5 publishes before P6 runs in CI; P6's retention dry run assumes a published run exists.
    gates.sdga("run", "--asset", "terrain/moss_stone", project=project)
    gates.sdga("publish", "--allow-unreviewed", project=project)

    assert gates.main(["p6", "--project", str(project), "--workdir", str(tmp_path)]) == 0
