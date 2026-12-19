"""Command-line entry points."""

from pathlib import Path

import pytest
from typer.testing import CliRunner

from tcf.cli import app
from tcf.config import get_settings
from tests.test_schemas_v2 import SOURCE_NC, _dictation, _pack

runner = CliRunner()


@pytest.fixture(autouse=True)
def _no_default_local(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("TCF_LOCAL_CONTENT_DIR", str(tmp_path / "absent"))
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


def test_validate_local_dir_accepts_non_commercial(tmp_path: Path) -> None:
    public, local = tmp_path / "content", tmp_path / "content-local"
    _pack(public, "dictation", [_dictation(id="di-b1-9002")])
    _pack(local, "dictation", [_dictation(source=SOURCE_NC)])
    result = runner.invoke(app, ["validate", str(public), "--local", str(local)])
    assert result.exit_code == 0, result.output
    assert "2 pack(s)" in result.output


def test_validate_rejects_non_commercial_in_public_dir(tmp_path: Path) -> None:
    _pack(tmp_path, "dictation", [_dictation(source=SOURCE_NC)])
    result = runner.invoke(app, ["validate", str(tmp_path)])
    assert result.exit_code == 1
    assert "content-local" in result.output


def test_default_local_dir_used_when_present(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    public, local = tmp_path / "content", tmp_path / "content-local"
    _pack(public, "dictation", [_dictation(id="di-b1-9002")])
    _pack(local, "dictation", [_dictation(source=SOURCE_NC)])
    monkeypatch.setenv("TCF_LOCAL_CONTENT_DIR", str(local))
    get_settings.cache_clear()
    result = runner.invoke(app, ["validate", str(public)])
    assert result.exit_code == 0, result.output
    assert "2 pack(s)" in result.output


def test_check_exits_one_on_errors(tmp_path: Path) -> None:
    from tests.test_schemas_v2 import _reading

    item = _reading(split="exam", exam_form="A")
    del item["questions"][0]["evidence"]
    _pack(tmp_path, "reading", [item])
    result = runner.invoke(app, ["check", str(tmp_path)])
    assert result.exit_code == 1
    assert "evidence is required" in result.output
