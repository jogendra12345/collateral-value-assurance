"""The MX-4 and MX-5 records, with exactly the fields of CVA-SPEC.md 10.6."""

from dataclasses import dataclass
from datetime import timedelta
from decimal import Decimal

from synthetic.bank_settings import Settings
from synthetic.portfolio import Groups, Property
from synthetic.seed import between, stream
from synthetic.valuations import Valuation, rounded

Record = dict[str, str | int | bool | None]
_CENT = Decimal("0.01")


@dataclass(frozen=True)
class BankData:
    properties: list[Record]
    loans: list[Record]
    borrower_groups: list[Record]
    valuations: list[Record]
    firms: list[Record]
    valuers: list[Record]


def make_records(
    properties: list[Property],
    groups: Groups,
    valuations: list[Valuation],
    settings: Settings,
) -> BankData:
    return BankData(
        properties=[_property(prop, settings) for prop in properties],
        loans=_loans(groups, valuations, settings),
        borrower_groups=[
            {"group_ref": group_ref(i), "name": f"Demo Borrower Group {i + 1:04}"}
            for i in range(len(groups.members))
        ],
        valuations=[_valuation(v, settings) for v in valuations],
        firms=_firms(settings),
        valuers=_valuers(settings),
    )


def group_ref(index: int) -> str:
    return f"G-{index + 1:05}"


def money(value: Decimal) -> str:
    return str(value.quantize(_CENT))


def _area(area: Decimal | None) -> str | None:
    return None if area is None else money(area)


def _property(prop: Property, settings: Settings) -> Record:
    return {
        "property_ref": prop.ref,
        "district": prop.district,
        "municipality": settings.market.district(prop.district).municipality,
        "property_type": prop.property_type,
        "plot_area_sqm": _area(prop.plot_area),
        "bua_sqm": _area(prop.bua),
        "unit_area_sqm": _area(prop.unit_area),
        "plot_no": prop.plot_no,
        "pin": prop.pin,
    }


def _loans(
    groups: Groups, valuations: list[Valuation], settings: Settings
) -> list[Record]:
    rng = stream(settings.market.seed, "portfolio/loans")
    rules = settings.portfolio.loans
    current = {v.prop.ref: v for v in valuations if v.status == "current"}
    found: list[Record] = []
    for index, group in enumerate(groups.members):
        category = rng.choice(rules.borrower_categories)
        for prop in group:
            valuation = current[prop.ref]
            share = between(
                rng, rules.outstanding_to_value[0], rules.outstanding_to_value[1]
            )
            outstanding = rounded(valuation.value * share, settings)
            if prop.report:
                outstanding = Decimal(prop.report.outstanding)
            change = between(
                rng, rules.origination_to_current[0], rules.origination_to_current[1]
            )
            months = rng.randint(*rules.origination_months_before)
            start = valuation.valuation_date - timedelta(days=30 * months)
            found.append(
                {
                    "loan_ref": "L" + prop.ref[1:],
                    "property_ref": prop.ref,
                    "borrower_ref": f"B-{index + 1:05}",
                    "group_ref": group_ref(index),
                    "borrower_category": category,
                    "purpose": rng.choice(rules.purposes),
                    "origination_value_qar": money(
                        rounded(valuation.value * change, settings)
                    ),
                    "origination_date": start.isoformat(),
                    "outstanding_qar": money(outstanding),
                    "as_of_date": settings.portfolio.as_of_date.isoformat(),
                }
            )
    return sorted(found, key=lambda loan: str(loan["loan_ref"]))


def registration_no(firm: str, valuer: int) -> str:
    return f"DEMO-{firm}-{valuer}"


def _valuation(valuation: Valuation, settings: Settings) -> Record:
    kind = settings.portfolio.kind(valuation.prop.property_type)
    return {
        "valuation_ref": valuation.ref,
        "property_ref": valuation.prop.ref,
        "firm_code": valuation.firm,
        "valuer_registration_no": registration_no(valuation.firm, valuation.valuer),
        "instruction_date": valuation.instruction_date.isoformat(),
        "inspection_date": valuation.inspection_date.isoformat(),
        "valuation_date": valuation.valuation_date.isoformat(),
        "report_date": valuation.report_date.isoformat(),
        "approach": kind.approach,
        "method": kind.method,
        "market_value_qar": money(valuation.value),
        "adopted_rate_sqm": money(valuation.rate),
        "rate_basis": kind.basis,
        "status": valuation.status,
        "defect_count": valuation.defects,
    }


def _firms(settings: Settings) -> list[Record]:
    return [
        {
            "firm_code": firm.code,
            "name": firm.name,
            "on_panel": firm.panel_expiry >= settings.market.demo_today,
            "panel_expiry_date": firm.panel_expiry.isoformat(),
            "rics_regulated": firm.rics_regulated,
        }
        for firm in settings.panel.firms
    ]


def _valuers(settings: Settings) -> list[Record]:
    expiry = settings.panel.valuer_registration_expiry.isoformat()
    return [
        {
            "registration_no": registration_no(firm.code, number),
            "firm_code": firm.code,
            "name": f"Demo Valuer {firm.code}-{number}",
            "registration_expiry": expiry,
        }
        for firm in settings.panel.firms
        for number in range(1, settings.panel.valuers_per_firm + 1)
    ]
