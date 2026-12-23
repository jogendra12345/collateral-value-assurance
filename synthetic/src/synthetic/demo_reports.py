"""SYN-011: the facts behind reports R1-R8, and which findings they can cause."""

from dataclasses import dataclass
from decimal import Decimal

from synthetic.bank_checks import by_property, day, number
from synthetic.bank_settings import Report, Settings
from synthetic.calendar import add_months
from synthetic.peers import Market
from synthetic.portfolio import Property
from synthetic.records import BankData, Record
from synthetic.valuations import reference_rate, rounded


@dataclass(frozen=True)
class Case:
    report: Report
    prop: Property
    value: Decimal
    reference: Decimal  # the peer median, or the configured rate
    loan: Record
    history: list[Record]  # current first, then older
    second: list[Record]


def make_cases(
    properties: list[Property], data: BankData, market: Market, settings: Settings
) -> list[Case]:
    current = by_property(data, "current")
    previous, second = by_property(data, "superseded"), by_property(data, "second")
    loans = {str(loan["property_ref"]): loan for loan in data.loans}
    cases = []
    for prop in properties:
        if prop.report is None:
            continue
        report = prop.report
        rate = reference_rate(prop, report.valuation_date, market, settings)
        area = prop.area(settings.portfolio.kind(prop.property_type).basis)
        cases.append(
            Case(
                report=report,
                prop=prop,
                value=rounded(rate * (1 + report.deviation) * area, settings),
                reference=rate,
                loan=loans[prop.ref],
                history=[*current[prop.ref], *previous.get(prop.ref, [])],
                second=second.get(prop.ref, []),
            )
        )
    return sorted(cases, key=lambda case: case.report.id)


def possible_findings(case: Case, market: Market, settings: Settings) -> list[str]:
    """The portfolio findings that CVA's rules would raise on the finished data."""
    limits = settings.portfolio.limits
    report, benchmarked = case.report, _benchmarked(case, settings)
    run = 1
    for item in case.history:
        if item["firm_code"] != report.firm:
            break
        run += 1
    edge = add_months(report.valuation_date, -limits.second_valuation_max_age_months)
    recent = any(day(v, "valuation_date") >= edge for v in case.second)
    large = number(case.loan, "outstanding_qar") > limits.dual_valuation_threshold_qar
    gaps = [abs(case.value / number(v, "market_value_qar") - 1) for v in case.second]
    area = case.prop.area(settings.portfolio.kind(case.prop.property_type).basis)
    away = abs(case.value / area / case.reference - 1)
    fired = {
        "GV-01": run >= limits.max_consecutive_same_firm,
        "GV-03": large and not recent,
        "VR-01": benchmarked and _drift(case, market) > limits.variance,
        "VR-02": any(gap > limits.variance for gap in gaps),
        "BM-01": benchmarked and away > limits.deviation,
    }
    return [rule for rule, raised in fired.items() if raised]


def _benchmarked(case: Case, settings: Settings) -> bool:
    return settings.portfolio.kind(case.prop.property_type).rate is None


def _drift(case: Case, market: Market) -> Decimal:
    """How far the change in value is from the change in the market (FR-5-1)."""
    before = case.history[0]
    place = (case.prop.district, case.prop.property_type)
    then = market.index(*place, day(before, "valuation_date"))
    now = market.index(*place, case.report.valuation_date)
    return abs(case.value / number(before, "market_value_qar") - now / then)


def report_problems(cases: list[Case], market: Market, settings: Settings) -> list[str]:
    problems = []
    today = settings.market.demo_today
    if len(cases) != 8:
        problems.append(f"SYN-011 {len(cases)} report properties")
    for case in cases:
        report = case.report
        fired = possible_findings(case, market, settings)
        for rule in sorted(set(fired) ^ set(report.planted)):
            state = "is not planned" if rule in fired else "does not fire"
            problems.append(f"SYN-011 {report.id} {rule} {state}")
        if not 0 <= (today - report.valuation_date).days <= 180:
            problems.append(f"SYN-011 {report.id} is not within 180 days of demo today")
        if not report.valuation_date <= report.report_date <= today:
            problems.append(f"SYN-011 {report.id} has dates out of order")
        expired = settings.firm(report.firm).panel_expiry < report.report_date
        if expired != (report.id == "R5"):
            problems.append(f"SYN-011 {report.id} has the wrong panel status")
    return problems


def facts(case: Case) -> dict[str, object]:
    """What G1 needs to write the report."""
    return {
        "report": case.report.id,
        "property_ref": case.prop.ref,
        "firm_code": case.report.firm,
        "valuation_date": case.report.valuation_date.isoformat(),
        "report_date": case.report.report_date.isoformat(),
        "market_value_qar": str(case.value),
        "planted": case.report.planted,
    }
