from collections import Counter

from synthetic.bank_checks import bank_problems
from synthetic.bank_settings import Settings
from synthetic.generate import Dataset
from synthetic.records import BankData

PROPERTY_FIELDS = {
    "property_ref", "district", "municipality", "property_type", "plot_area_sqm",
    "bua_sqm", "unit_area_sqm", "plot_no", "pin",
}  # fmt: skip
LOAN_FIELDS = {
    "loan_ref", "property_ref", "borrower_ref", "group_ref", "borrower_category",
    "purpose", "origination_value_qar", "origination_date", "outstanding_qar",
    "as_of_date",
}  # fmt: skip


def test_syn_009_counts_and_contract_fields(data: Dataset) -> None:
    assert len(data.bank.properties) == 2000
    assert len(data.bank.borrower_groups) == 1400
    assert all(set(item) == PROPERTY_FIELDS for item in data.bank.properties)
    assert all(set(item) == LOAN_FIELDS for item in data.bank.loans)


def test_syn_009_one_loan_per_property_with_a_group(data: Dataset) -> None:
    refs = [item["property_ref"] for item in data.bank.properties]
    assert Counter(loan["property_ref"] for loan in data.bank.loans) == Counter(refs)
    assert {loan["group_ref"] for loan in data.bank.loans} == {
        group["group_ref"] for group in data.bank.borrower_groups
    }


def test_syn_009_most_groups_have_one_loan_and_none_more_than_15(data: Dataset) -> None:
    sizes = Counter(Counter(loan["group_ref"] for loan in data.bank.loans).values())
    assert sizes[1] > 700
    assert max(sizes) <= 15


def test_syn_009_most_properties_are_residential(data: Dataset) -> None:
    residential = {"residential_unit", "residence", "residential_building"}
    count = sum(p["property_type"] in residential for p in data.bank.properties)
    assert count > 1000


def test_syn_009_second_loan_on_a_property_is_found(
    data: Dataset, bank: BankData, settings: Settings
) -> None:
    bank.loans[0]["property_ref"] = bank.loans[1]["property_ref"]
    found = bank_problems(bank, data.market, settings)
    assert "SYN-009 a property without exactly one loan" in found
