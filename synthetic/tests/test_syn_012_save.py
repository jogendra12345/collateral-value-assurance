import hashlib
import json
from collections.abc import Iterable
from dataclasses import replace
from pathlib import Path

import pytest
from conftest import CONFIG

from synthetic.__main__ import main, with_seed
from synthetic.bank_settings import Settings
from synthetic.bulletins import Bulletin
from synthetic.generate import Dataset, RulesBroken, save
from synthetic.settings import SettingsError


def fake_pdfs(bulletins: list[Bulletin]) -> Iterable[bytes]:
    return [f"pdf {bulletin.name}".encode() for bulletin in bulletins]


def tree(folder: Path) -> dict[str, str]:
    return {
        file.relative_to(folder).as_posix(): hashlib.sha256(
            file.read_bytes()
        ).hexdigest()
        for file in folder.rglob("*")
        if file.is_file()
    }


def test_syn_012_command_saves_every_file_and_repeats_exactly(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("CVA_SEED", raising=False)
    first, second = tmp_path / "a", tmp_path / "b"
    for out in (first, second):
        assert main(["--config", str(CONFIG), "--out", str(out)], fake_pdfs) == 0
    files = tree(first)
    assert files == tree(second)
    assert len(files) == 260 * 3 + 6 + 1
    manifest = json.loads((first / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["files"] == {k: v for k, v in files.items() if k != "manifest.json"}
    assert manifest["seed"] == 7319
    assert manifest["rows"]["sales"] == 25000
    assert len(manifest["planted_errors"]) == 650
    assert [report["report"] for report in manifest["reports"]] == [
        f"R{i}" for i in range(1, 9)
    ]


def test_syn_012_broken_rule_keeps_the_earlier_output(
    tmp_path: Path, data: Dataset, settings: Settings
) -> None:
    out = tmp_path / "out"
    save(data, settings, CONFIG, out, fake_pdfs)
    before = tree(out)
    broken = replace(data, sales=data.sales[:20000])
    with pytest.raises(RulesBroken, match="SYN-003 20000 rows"):
        save(broken, settings, CONFIG, out, fake_pdfs)
    assert tree(out) == before


def test_syn_012_failed_pdf_keeps_the_earlier_output(
    tmp_path: Path, data: Dataset, settings: Settings
) -> None:
    def failing(bulletins: list[Bulletin]) -> Iterable[bytes]:
        yield b"one"
        raise RuntimeError("no fonts")

    out = tmp_path / "out"
    save(data, settings, CONFIG, out, fake_pdfs)
    before = tree(out)
    with pytest.raises(RuntimeError):
        save(data, settings, CONFIG, out, failing)
    assert tree(out) == before
    assert [path.name for path in tmp_path.iterdir()] == ["out"]


def test_syn_012_command_reports_a_bad_setting(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    out = tmp_path / "out"
    assert main(["--config", str(tmp_path), "--out", str(out)], fake_pdfs) == 1
    assert "market.yaml" in capsys.readouterr().err
    assert not out.exists()


def test_syn_001_cva_seed_replaces_the_configured_seed(settings: Settings) -> None:
    assert with_seed(settings, None).market.seed == 7319
    assert with_seed(settings, "42").market.seed == 42
    with pytest.raises(SettingsError, match="CVA_SEED"):
        with_seed(settings, "-1")
