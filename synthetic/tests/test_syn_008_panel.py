import re
import shutil
from datetime import date
from pathlib import Path

import pytest
from conftest import CONFIG

from synthetic.bank_checks import bank_problems
from synthetic.bank_settings import Settings, load_settings
from synthetic.generate import Dataset
from synthetic.records import BankData
from synthetic.settings import SettingsError

FIRM_FIELDS = {"firm_code", "name", "on_panel", "panel_expiry_date", "rics_regulated"}
VALUER_FIELDS = {"registration_no", "firm_code", "name", "registration_expiry"}


def test_syn_008_twelve_firms_with_the_contract_fields(data: Dataset) -> None:
    assert [f["firm_code"] for f in data.bank.firms] == [
        f"V{i:02}" for i in range(1, 13)
    ]
    assert all(set(firm) == FIRM_FIELDS for firm in data.bank.firms)
    assert all(set(valuer) == VALUER_FIELDS for valuer in data.bank.valuers)
    assert {v["firm_code"] for v in data.bank.valuers} == {
        f["firm_code"] for f in data.bank.firms
    }


def test_syn_008_only_v11_has_expired(data: Dataset) -> None:
    assert [f["firm_code"] for f in data.bank.firms if not f["on_panel"]] == ["V11"]


def test_syn_008_firm_without_a_name_check_is_refused(tmp_path: Path) -> None:
    folder = tmp_path / "config"
    shutil.copytree(CONFIG, folder)
    file = folder / "valuers.yaml"
    text = file.read_text(encoding="utf-8")
    file.write_text(re.sub(r"\n    name_check:.*", "", text, count=1), encoding="utf-8")
    with pytest.raises(SettingsError, match="name_check"):
        load_settings(folder)


def test_syn_008_report_after_panel_expiry_is_found(
    data: Dataset, bank: BankData, settings: Settings
) -> None:
    item = next(v for v in bank.valuations if v["firm_code"] == "V11")
    item["report_date"] = date(2026, 6, 1).isoformat()
    found = bank_problems(bank, data.market, settings)
    assert any("after its firm's panel expiry" in problem for problem in found)


def test_syn_008_defects_outside_the_profile_are_found(
    data: Dataset, bank: BankData, settings: Settings
) -> None:
    next(v for v in bank.valuations if v["firm_code"] == "V07")["defect_count"] = 1
    found = bank_problems(bank, data.market, settings)
    assert found == ["SYN-008 V07 has defects outside its profile"]
