import shutil
from pathlib import Path

import pytest
import yaml
from conftest import CONFIG

from synthetic.settings import MarketSettings, SettingsError, load_market


def changed(tmp_path: Path, **changes: object) -> Path:
    shutil.copytree(CONFIG, tmp_path / "config")
    file = tmp_path / "config" / "market.yaml"
    data = yaml.safe_load(file.read_text(encoding="utf-8"))
    for key, value in changes.items():
        if value is None:
            del data[key]
        else:
            data[key] = value
    file.write_text(yaml.safe_dump(data), encoding="utf-8")
    return tmp_path / "config"


def test_syn_002_has_the_municipalities_and_districts_of_the_spec(
    market: MarketSettings,
) -> None:
    assert len(market.municipalities) == 8
    assert {district.name for district in market.districts} == {
        "West Bay", "The Pearl", "Lusail", "Al Sadd", "Al Waab",
        "Msheireb", "Al Wakra", "Al Rayyan", "Al Gharrafa", "Umm Salal",
    }  # fmt: skip
    assert market.seed == 7319
    assert len(market.benchmark_cells()) == 30


@pytest.mark.parametrize(
    ("changes", "named"),
    [
        ({"sigma": None}, "sigma"),
        ({"rows": -1}, "rows"),
        ({"surprise": 1}, "surprise"),
        ({"partial_share": "1.5"}, "partial_share"),
    ],
)
def test_syn_002_bad_setting_is_named(
    tmp_path: Path, changes: dict[str, object], named: str
) -> None:
    with pytest.raises(SettingsError, match=named):
        load_market(changed(tmp_path, **changes))


def test_syn_002_district_in_unknown_municipality_is_refused(tmp_path: Path) -> None:
    with pytest.raises(SettingsError, match="municipality"):
        load_market(
            changed(tmp_path, municipalities=[{"name": "X", "bulletin_name": "X"}])
        )


def test_syn_002_assumptions_are_marked() -> None:
    text = (CONFIG / "market.yaml").read_text(encoding="utf-8")
    for key in (
        "rows_tolerance",
        "misspelled_district",
        "unknown_label",
        "outlier_factor",
    ):
        line = next(
            line for line in text.splitlines() if line.strip().startswith(key + ":")
        )
        assert "[ASSUMPTION — VERIFY]" in line, key
