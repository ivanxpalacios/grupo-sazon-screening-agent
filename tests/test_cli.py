"""The command line refuses to start without the local copy of the catalog."""

from pathlib import Path

import pytest

from sazi import cli


@pytest.mark.parametrize("command", [["chat"], ["cases", "1"]])
def test_without_the_catalog_no_mode_starts_and_it_says_how_to_get_it(
    command: list[str], tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(cli, "CATALOG", tmp_path / "missing.csv")

    assert cli.main(command) == 2

    assert "scripts/update_catalog.py" in capsys.readouterr().err
