from __future__ import annotations

import subprocess
from pathlib import Path

import pytest

from tools.register_review import main

STALE_REGISTER = """\
schema: 1
updated: "2020-01-01"
components:
  - id: test-model
    name: Test model
    category: image
    license: Apache-2.0
    model_use: allowed
    output_use: allowed
    training_use: allowed
    revenue_cap_usd: null
    source: https://example.com/licence
    evidence: primary
    status: conditional
    notes: Fixture only.
"""


class FakeGh:
    def __init__(self, existing: str = "") -> None:
        self.existing = existing
        self.calls: list[list[str]] = []

    def __call__(self, command: list[str], **kwargs: object) -> subprocess.CompletedProcess[str]:
        self.calls.append(command)
        if command[1:3] == ["issue", "list"]:
            return subprocess.CompletedProcess(command, 0, stdout=self.existing, stderr="")
        return subprocess.CompletedProcess(command, 0, stdout="", stderr="")


def write_stale(path: Path) -> Path:
    path.write_text(STALE_REGISTER, encoding="utf-8")
    return path


def test_stale_register_creates_an_assigned_issue(tmp_path: Path) -> None:
    register = write_stale(tmp_path / "register.yaml")
    fake = FakeGh()

    status = main(
        ["--register", str(register), "check", "--assignee", "octocat", "--max-age-days", "90"],
        runner=fake,
    )

    assert status == 1
    create = next(call for call in fake.calls if call[1:3] == ["issue", "create"])
    assert create[create.index("--assignee") + 1] == "octocat"
    assert create[create.index("--title") + 1] == "Licence register review (stale)"
    assert "area: licensing" in create
    assert "phase:modernization" in create
    body = create[create.index("--body") + 1]
    assert "register is stale" in body
    assert "Do not edit a licence row" in body


def test_existing_issue_is_reassigned_and_commented_not_duplicated(tmp_path: Path) -> None:
    register = write_stale(tmp_path / "register.yaml")
    fake = FakeGh(existing="42\n")

    status = main(
        ["--register", str(register), "check", "--assignee", "octocat", "--max-age-days", "90"],
        runner=fake,
    )

    assert status == 1
    assert ["gh", "issue", "edit", "42", "--add-assignee", "octocat"] in fake.calls
    comment = next(call for call in fake.calls if call[1:3] == ["issue", "comment"])
    assert comment[3] == "42"
    assert "register is stale" in comment[comment.index("--body") + 1]
    assert not any(call[1:3] == ["issue", "create"] for call in fake.calls)


def test_dry_run_does_not_call_gh(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    register = write_stale(tmp_path / "register.yaml")

    def fail(*args: object, **kwargs: object) -> subprocess.CompletedProcess[str]:
        raise AssertionError("gh must not run in dry-run mode")

    status = main(
        ["--register", str(register), "check", "--dry-run", "--max-age-days", "90"],
        runner=fail,
    )

    assert status == 1
    assert "register is stale" in capsys.readouterr().out


def test_missing_assignee_is_a_clear_error(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    register = write_stale(tmp_path / "register.yaml")
    monkeypatch.delenv("REVIEW_ASSIGNEE", raising=False)
    monkeypatch.delenv("GITHUB_REPOSITORY_OWNER", raising=False)
    fake = FakeGh()

    status = main(["--register", str(register), "check", "--max-age-days", "90"], runner=fake)

    assert status == 2
    assert fake.calls == []
    assert "no assignee" in capsys.readouterr().err
