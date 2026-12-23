from dataclasses import replace

from synthetic.bank_settings import Settings
from synthetic.demo_reports import Case, possible_findings, report_problems
from synthetic.generate import Dataset


def case(data: Dataset, name: str) -> Case:
    return next(case for case in data.cases if case.report.id == name)


def test_syn_011_each_report_can_cause_only_its_planted_findings(
    data: Dataset, settings: Settings
) -> None:
    found = {
        c.report.id: possible_findings(c, data.market, settings) for c in data.cases
    }
    assert found == {
        "R1": ["GV-01"], "R2": [], "R3": ["BM-01"], "R4": [],
        "R5": ["GV-03"], "R6": ["VR-02"], "R7": [], "R8": [],
    }  # fmt: skip


def test_syn_011_reports_are_the_ones_of_the_spec(data: Dataset) -> None:
    assert [
        (c.report.id, c.prop.property_type, c.prop.district, c.report.firm)
        for c in data.cases
    ] == [
        ("R1", "residence", "Al Waab", "V05"),
        ("R2", "residential_unit", "Lusail", "V02"),
        ("R3", "residential_unit", "The Pearl", "V03"),
        ("R4", "commercial_shop", "Al Sadd", "V07"),
        ("R5", "vacant_land", "Al Wakra", "V11"),
        ("R6", "commercial_admin_building", "West Bay", "V08"),
        ("R7", "residential_building", "Al Rayyan", "V01"),
        ("R8", "residential_unit", "Al Gharrafa", "V09"),
    ]


def test_syn_011_r1_has_exactly_two_earlier_valuations_by_v05(data: Dataset) -> None:
    assert [v["firm_code"] for v in case(data, "R1").history] == ["V05", "V05"]


def test_syn_011_unplanned_finding_names_report_and_rule(
    data: Dataset, settings: Settings
) -> None:
    r7 = case(data, "R7")
    large = replace(r7, loan={**r7.loan, "outstanding_qar": "20000001.00"})
    cases = [large if c is r7 else c for c in data.cases]
    assert report_problems(cases, data.market, settings) == [
        "SYN-011 R7 GV-03 is not planned"
    ]


def test_syn_011_loan_of_exactly_the_threshold_is_allowed(
    data: Dataset, settings: Settings
) -> None:
    r7 = case(data, "R7")
    edge = replace(r7, loan={**r7.loan, "outstanding_qar": "20000000.00"})
    assert possible_findings(edge, data.market, settings) == []


def test_syn_011_missing_planted_finding_is_found(
    data: Dataset, settings: Settings
) -> None:
    r1 = case(data, "R1")
    cases = [replace(r1, history=r1.history[:1]) if c is r1 else c for c in data.cases]
    assert report_problems(cases, data.market, settings) == [
        "SYN-011 R1 GV-01 does not fire"
    ]
