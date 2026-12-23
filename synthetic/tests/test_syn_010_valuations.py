from datetime import date
from decimal import Decimal
from statistics import mean, median

import pytest

from synthetic.bank_checks import (
    bank_problems,
    by_property,
    concentrated_groups,
    day,
    firm_deviations,
)
from synthetic.bank_settings import Settings
from synthetic.generate import Dataset, make_dataset, problems
from synthetic.records import BankData
from synthetic.valuations import first_valuation_day

FIELDS = {
    "valuation_ref", "property_ref", "firm_code", "valuer_registration_no",
    "instruction_date", "inspection_date", "valuation_date", "report_date", "approach",
    "method", "market_value_qar", "adopted_rate_sqm", "rate_basis", "status",
    "defect_count",
}  # fmt: skip


def test_syn_010_contract_fields_and_known_valuers(data: Dataset) -> None:
    valuers = {(v["registration_no"], v["firm_code"]) for v in data.bank.valuers}
    for item in data.bank.valuations:
        assert set(item) == FIELDS
        assert (item["valuer_registration_no"], item["firm_code"]) in valuers


def test_syn_010_shares_of_each_kind(data: Dataset) -> None:
    assert len(by_property(data.bank, "current")) == 2000
    assert len(by_property(data.bank, "superseded")) == 600
    assert len(by_property(data.bank, "second")) == 300
    old = [
        v for v in data.bank.valuations
        if v["status"] == "current" and day(v, "valuation_date") < date(2025, 12, 1)
    ]  # fmt: skip
    assert len(old) == 160


def test_syn_010_no_valuation_before_5_december_2022(
    data: Dataset, settings: Settings
) -> None:
    assert first_valuation_day(settings) == date(2022, 12, 5)
    assert min(day(v, "valuation_date") for v in data.bank.valuations) >= date(
        2022, 12, 5
    )


def test_syn_010_firm_profiles_can_be_measured(
    data: Dataset, settings: Settings
) -> None:
    deviations = firm_deviations(data.bank, data.market, settings)
    for firm in settings.panel.firms:
        assert abs(mean(deviations[firm.code]) - firm.deviation_mean) <= Decimal("0.02")
        days = [
            (day(v, "report_date") - day(v, "instruction_date")).days
            for v in data.bank.valuations if v["firm_code"] == firm.code
        ]  # fmt: skip
        assert firm.turnaround_days[0] <= median(days) <= firm.turnaround_days[1]


def test_syn_010_only_v03_is_far_above_the_market(
    data: Dataset, settings: Settings
) -> None:
    deviations = firm_deviations(data.bank, data.market, settings)
    high = [code for code, found in deviations.items() if mean(found) > Decimal("0.05")]
    assert high == ["V03"]
    assert all(len(found) >= 20 for found in deviations.values())


def test_syn_010_only_the_planted_groups_are_concentrated(
    data: Dataset, settings: Settings
) -> None:
    found = concentrated_groups(data.bank, settings)
    assert sorted(found.values()) == ["V02", "V05", "V09"]


@pytest.mark.parametrize(
    ("field", "value", "problem"),
    [
        ("valuation_date", "2022-12-04", "less than 12 months of bulletins"),
        ("report_date", "2026-12-02", "dates out of order"),
        ("inspection_date", "2026-12-01", "dates out of order"),
    ],
)
def test_syn_010_bad_date_is_found_and_named(
    data: Dataset,
    bank: BankData,
    settings: Settings,
    field: str,
    value: str,
    problem: str,
) -> None:
    bank.valuations[0][field] = value
    found = bank_problems(bank, data.market, settings)
    ref = str(bank.valuations[0]["valuation_ref"])
    assert any(ref in text and problem in text for text in found)


def test_syn_010_wrong_profile_is_found(
    data: Dataset, bank: BankData, settings: Settings
) -> None:
    for item in bank.valuations:
        if item["firm_code"] == "V04":
            item["market_value_qar"] = str(Decimal(str(item["market_value_qar"])) * 2)
    found = bank_problems(bank, data.market, settings)
    assert any("V04 deviates" in problem for problem in found)


def test_syn_010_extra_concentrated_group_is_found(
    data: Dataset, bank: BankData, settings: Settings
) -> None:
    known = concentrated_groups(bank, settings)
    members: dict[str, list[str]] = {}
    for loan in bank.loans:
        members.setdefault(str(loan["group_ref"]), []).append(str(loan["property_ref"]))
    group = next(g for g, refs in members.items() if len(refs) > 1 and g not in known)
    for item in bank.valuations:
        if item["property_ref"] in members[group]:
            item["firm_code"] = "V01"
    found = bank_problems(bank, data.market, settings)
    assert any("one firm above the limit" in problem for problem in found)


def test_syn_010_too_few_large_loans_is_found(
    data: Dataset, bank: BankData, settings: Settings
) -> None:
    for loan in bank.loans:
        loan["outstanding_qar"] = "1000000.00"
    found = bank_problems(bank, data.market, settings)
    assert found == ["SYN-010 only 0 large loans without a second valuation"]


@pytest.mark.parametrize("seed", [1, 2, 3])
def test_syn_001_every_rule_holds_for_another_seed(
    settings: Settings, seed: int
) -> None:
    from dataclasses import replace

    market = settings.market.model_copy(update={"seed": seed})
    other = replace(settings, market=market)
    assert problems(make_dataset(other), other) == []
