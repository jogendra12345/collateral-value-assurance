"""SYN-010, SYN-011: current, previous and second valuations."""

import random
from dataclasses import dataclass, replace
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal

from synthetic.bank_settings import Settings
from synthetic.calendar import add_months, whole_weeks
from synthetic.peers import Market
from synthetic.portfolio import Property, base_rate
from synthetic.seed import even_normals, stream

_MAX_REPORT_DELAY = 3  # days from valuation to report; below every turnaround


@dataclass(frozen=True)
class Valuation:
    ref: str
    prop: Property
    firm: str
    status: str  # current, superseded, second
    valuer: int
    instruction_date: date
    inspection_date: date
    valuation_date: date
    report_date: date
    defects: int
    deviation: Decimal | None = None  # planned distance from the median
    rate: Decimal = Decimal(0)
    value: Decimal = Decimal(0)


def first_valuation_day(settings: Settings) -> date:
    """The first day with enough bulletins before it."""
    weeks = whole_weeks(settings.market.period_start, settings.market.period_end)
    return add_months(weeks[0].start, settings.portfolio.min_history_months)


def make_valuations(
    properties: list[Property],
    firms: dict[str, str],
    market: Market,
    settings: Settings,
) -> list[Valuation]:
    maker = _Maker(settings)
    current = maker.current(properties, firms)
    planned = [*current, *maker.previous(current), *maker.second(current)]
    numbered = [replace(v, ref=f"VAL-{i:05}") for i, v in enumerate(planned, start=1)]
    return _with_values(numbered, market, settings)


class _Maker:
    """Chooses firms and dates; the values follow once every valuation is known."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.today = settings.market.demo_today
        self.first = first_valuation_day(settings)
        self.rng = stream(settings.market.seed, "valuations/dates")

    def current(
        self, properties: list[Property], firms: dict[str, str]
    ) -> list[Valuation]:
        rules = self.settings.portfolio.current
        edge = add_months(self.today, -rules.older_than_months)
        oldest = add_months(self.today, -rules.max_age_months)
        free = [p for p in properties if not p.report]
        count = round(len(properties) * rules.older_share)
        older = {p.ref for p in self.rng.sample(free, count)}
        made = []
        for prop in properties:
            firm = firms[prop.ref]
            if prop.report:
                day = prop.report.current.valuation_date
            elif prop.ref in older:
                day = self._day(oldest, edge - timedelta(days=1))
            else:
                day = self._day(edge, self._latest(firm))
            made.append(self._valuation(prop, firm, "current", day))
        return made

    def previous(self, current: list[Valuation]) -> list[Valuation]:
        rules = self.settings.portfolio.previous
        edge = add_months(
            self.today, -self.settings.portfolio.current.older_than_months
        )
        fixed = [v for v in current if v.prop.report and _report_chain(v)]
        free = [v for v in current if not v.prop.report]
        recent = [v for v in free if v.valuation_date >= edge]
        chains = self.rng.sample(recent, rules.same_firm_chains)
        chained = {v.prop.ref for v in chains}
        count = round(len(current) * rules.share) - len(chains) - len(fixed)
        single = self.rng.sample([v for v in free if v.prop.ref not in chained], count)
        made = []
        for valuation in fixed:
            made += self._chain(valuation, _report_chain(valuation))
        for valuation in chains:
            made += self._chain(valuation, 2)
        for valuation in single:
            made.append(self._before(valuation, self._other_firm(valuation.firm)))
        return made

    def second(self, current: list[Valuation]) -> list[Valuation]:
        rules = self.settings.portfolio.second
        fixed = [v for v in current if v.prop.report and v.prop.report.second]
        free = [v for v in current if not v.prop.report]
        count = round(len(current) * rules.share) - len(fixed)
        made = []
        for valuation in fixed + self.rng.sample(free, count):
            firm = self._other_firm(valuation.firm)
            low = max(
                self.first, valuation.valuation_date - timedelta(days=rules.within_days)
            )
            high = valuation.valuation_date + timedelta(days=rules.within_days)
            day = self._day(low, min(high, self._latest(firm)))
            made.append(self._valuation(valuation.prop, firm, "second", day))
        return made

    def _chain(self, valuation: Valuation, length: int) -> list[Valuation]:
        made = []
        for _ in range(length):
            valuation = self._before(valuation, valuation.firm)
            made.append(valuation)
        return made

    def _before(self, valuation: Valuation, firm: str) -> Valuation:
        nearest, farthest = self.settings.portfolio.previous.gap_months
        low = max(self.first, add_months(valuation.valuation_date, -farthest))
        day = self._day(low, add_months(valuation.valuation_date, -nearest))
        return self._valuation(valuation.prop, firm, "superseded", day)

    def _other_firm(self, firm: str) -> str:
        """Another firm that is still on the panel; it can value on any date."""
        return self.rng.choice(
            [
                item.code
                for item in self.settings.panel.firms
                if item.code != firm and item.panel_expiry >= self.today
            ]
        )

    def _latest(self, firm: str) -> date:
        """The last valuation date whose report is on time and while on the panel."""
        end = min(self.today, self.settings.firm(firm).panel_expiry)
        return end - timedelta(days=_MAX_REPORT_DELAY)

    def _day(self, low: date, high: date) -> date:
        return low + timedelta(days=self.rng.randint(0, (high - low).days))

    def _valuation(
        self, prop: Property, firm: str, status: str, day: date
    ) -> Valuation:
        rng = self.rng
        profile = self.settings.firm(firm)
        report = day + timedelta(days=rng.randint(1, _MAX_REPORT_DELAY))
        instruction = report - timedelta(days=rng.randint(*profile.turnaround_days))
        defects = getattr(self.settings.panel.defects, profile.defects)
        return Valuation(
            ref="",
            prop=prop,
            firm=firm,
            status=status,
            valuer=rng.randint(1, self.settings.panel.valuers_per_firm),
            instruction_date=instruction,
            inspection_date=self._day(instruction, day),
            valuation_date=day,
            report_date=report,
            defects=rng.randint(*defects),
        )


def _report_chain(valuation: Valuation) -> int:
    report = valuation.prop.report
    return report.previous_same_firm if report else 0


# --- values ---------------------------------------------------------------------------


def _with_values(
    valuations: list[Valuation], market: Market, settings: Settings
) -> list[Valuation]:
    deviations = _deviations(valuations, settings)
    return [
        _valued(
            v, reference_rate(v.prop, v.valuation_date, market, settings), d, settings
        )
        for v, d in zip(valuations, deviations, strict=True)
    ]


def reference_rate(
    prop: Property, day: date, market: Market, settings: Settings
) -> Decimal:
    """The peer median; for a type that is not benchmarked, the configured rate."""
    if settings.portfolio.kind(prop.property_type).rate is None:
        return market.peer_median(prop.district, prop.property_type, day)
    return base_rate(prop, settings)


def _deviations(valuations: list[Valuation], settings: Settings) -> list[Decimal]:
    """Each firm's profile, spread evenly over its valuations."""
    groups: dict[tuple[str, bool], list[int]] = {}
    for index, valuation in enumerate(valuations):
        rate = settings.portfolio.kind(valuation.prop.property_type).rate
        groups.setdefault((valuation.firm, rate is None), []).append(index)
    found = [Decimal(0)] * len(valuations)
    for (code, benchmarked), members in sorted(groups.items()):
        rng: random.Random = stream(
            settings.market.seed, f"valuations/deviations/{code}/{benchmarked}"
        )
        firm = settings.firm(code)
        for index, draw in zip(members, even_normals(rng, len(members)), strict=True):
            found[index] = firm.deviation_mean + firm.deviation_sigma * draw
    for index, valuation in enumerate(valuations):
        if valuation.prop.report and valuation.status != "second":
            found[index] = valuation.prop.report.current.deviation
    return found


def _valued(
    valuation: Valuation, rate: Decimal, deviation: Decimal, settings: Settings
) -> Valuation:
    report = valuation.prop.report
    basis = settings.portfolio.kind(valuation.prop.property_type).basis
    if report and valuation.status == "second":
        gap = settings.reports.second_valuation_gap
        deviation = (1 + report.deviation) / (1 + gap) - 1
    value = rounded(rate * (1 + deviation) * valuation.prop.area(basis), settings)
    adopted = value / valuation.prop.area(basis)
    return replace(valuation, deviation=deviation, rate=adopted, value=value)


def rounded(value: Decimal, settings: Settings) -> Decimal:
    unit = Decimal(settings.portfolio.value_rounding)
    return (value / unit).to_integral_value(ROUND_HALF_UP) * unit
