"""SYN-012: the portfolio rules (SYN-008 to SYN-011), read from the finished records."""

from collections import Counter
from datetime import date
from decimal import Decimal
from statistics import mean, median

from synthetic.bank_settings import Settings
from synthetic.calendar import add_months
from synthetic.peers import Market
from synthetic.records import BankData, Record
from synthetic.valuations import first_valuation_day

_AREAS = {"plot": "plot_area_sqm", "bua": "bua_sqm", "unit": "unit_area_sqm"}
_FIDELITY = Decimal("0.02")  # CVA-SPEC.md AC-6-4


def day(record: Record, field: str) -> date:
    return date.fromisoformat(str(record[field]))


def number(record: Record, field: str) -> Decimal:
    return Decimal(str(record[field]))


def by_property(data: BankData, status: str) -> dict[str, list[Record]]:
    """Valuations of one status per property, newest first."""
    found: dict[str, list[Record]] = {}
    for item in sorted(
        data.valuations, key=lambda v: str(v["valuation_date"]), reverse=True
    ):
        if item["status"] == status:
            found.setdefault(str(item["property_ref"]), []).append(item)
    return found


def bank_problems(data: BankData, market: Market, settings: Settings) -> list[str]:
    return [
        *_counts(data, settings),
        *_dates(data, settings),
        *_shares(data, settings),
        *_profiles(data, market, settings),
        *_focus(data, settings),
        *_groups(data, settings),
        *_large_loans(data, settings),
    ]


def _counts(data: BankData, settings: Settings) -> list[str]:
    rules = settings.portfolio
    refs = [str(item["property_ref"]) for item in data.properties]
    loans = Counter(str(item["property_ref"]) for item in data.loans)
    groups = {str(item["group_ref"]) for item in data.borrower_groups}
    current = Counter(
        str(v["property_ref"]) for v in data.valuations if v["status"] == "current"
    )
    once = Counter(refs)
    sizes = Counter(str(item["group_ref"]) for item in data.loans)
    checks = {
        f"SYN-009 {len(refs)} properties": len(once) == len(refs) == rules.properties,
        "SYN-009 a property without exactly one loan": loans == once,
        "SYN-010 a property without exactly one current valuation": current == once,
        "SYN-009 a loan without a group, or the reverse": set(sizes) == groups,
        "SYN-009 a group of more than 15 properties": max(sizes.values()) <= 15,
        f"SYN-009 {len(groups)} groups": abs(len(groups) - rules.groups)
        <= rules.groups_tolerance,
        f"SYN-008 {len(data.firms)} firms": len(data.firms) == 12,
    }
    return [problem for problem, good in checks.items() if not good]


def _dates(data: BankData, settings: Settings) -> list[str]:
    first, today = first_valuation_day(settings), settings.market.demo_today
    oldest = add_months(today, -settings.portfolio.current.max_age_months)
    expiry = {str(f["firm_code"]): day(f, "panel_expiry_date") for f in data.firms}
    found = []
    for item in data.valuations:
        ref, valued = item["valuation_ref"], day(item, "valuation_date")
        report = day(item, "report_date")
        steps = [
            day(item, f)
            for f in ("instruction_date", "inspection_date", "valuation_date")
        ]
        if valued < first:
            found.append(
                f"SYN-010 {ref} has less than 12 months of bulletins before it"
            )
        if [*steps, report, today] != sorted([*steps, report, today]):
            found.append(f"SYN-010 {ref} has dates out of order")
        if report > expiry[str(item["firm_code"])]:
            found.append(f"SYN-008 {ref} is reported after its firm's panel expiry")
        if item["status"] == "current" and valued < oldest:
            found.append(f"SYN-010 {ref} is a current valuation that is too old")
    for valuer in data.valuers:
        if day(valuer, "registration_expiry") < today:
            found.append(f"SYN-008 {valuer['registration_no']} is not registered")
    return found


def _near(name: str, count: int, total: int, share: Decimal) -> list[str]:
    """ "About": within one percentage point."""
    if abs(Decimal(count) / total - share) > Decimal("0.01"):
        return [f"SYN-010 {name}: {count} of {total}, expected about {share}"]
    return []


def _shares(data: BankData, settings: Settings) -> list[str]:
    rules, total = settings.portfolio, len(data.properties)
    current = by_property(data, "current")
    previous, second = by_property(data, "superseded"), by_property(data, "second")
    edge = add_months(settings.market.demo_today, -rules.current.older_than_months)
    old = sum(day(found[0], "valuation_date") < edge for found in current.values())
    problems = [
        *_near("current older than 12 months", old, total, rules.current.older_share),
        *_near("with a previous valuation", len(previous), total, rules.previous.share),
        *_near("with a second valuation", len(second), total, rules.second.share),
    ]
    nearest, farthest = rules.previous.gap_months
    chains = 0
    for ref, older in previous.items():
        line = [current[ref][0], *older]
        chains += len(line) >= 3 and len({v["firm_code"] for v in line[:3]}) == 1
        for newer, before in zip(line, older, strict=False):
            last, then = day(newer, "valuation_date"), day(before, "valuation_date")
            if not add_months(last, -farthest) <= then <= add_months(last, -nearest):
                problems.append(
                    f"SYN-010 {before['valuation_ref']} is not 12-18 months back"
                )
    if chains < rules.previous.same_firm_chains:
        problems.append(f"SYN-010 {chains} properties with one firm 3 times in a row")
    for ref, found in second.items():
        if found[0]["firm_code"] == current[ref][0]["firm_code"]:
            problems.append(f"SYN-010 {ref} has a second valuation by the same firm")
    return problems


def firm_deviations(
    data: BankData, market: Market, settings: Settings
) -> dict[str, list[Decimal]]:
    """Each firm's distances from the peer median, as CVA will measure them (FR-6-2)."""
    places = {str(p["property_ref"]): p for p in data.properties}
    found: dict[str, list[Decimal]] = {}
    for item in data.valuations:
        prop = places[str(item["property_ref"])]
        district, kind = str(prop["district"]), str(prop["property_type"])
        rules = settings.portfolio.kind(kind)
        if rules.rate is None:
            rate = number(item, "market_value_qar") / number(prop, _AREAS[rules.basis])
            peers = market.peer_median(district, kind, day(item, "valuation_date"))
            found.setdefault(str(item["firm_code"]), []).append(rate / peers - 1)
    return found


def _profiles(data: BankData, market: Market, settings: Settings) -> list[str]:
    deviations = firm_deviations(data, market, settings)
    problems = []
    for firm in settings.panel.firms:
        own = [v for v in data.valuations if v["firm_code"] == firm.code]
        measured = mean(deviations[firm.code])
        if abs(measured - firm.deviation_mean) > _FIDELITY:
            problems.append(f"SYN-010 {firm.code} deviates {measured:.3f} on average")
        turnaround = median(
            (day(v, "report_date") - day(v, "instruction_date")).days for v in own
        )
        low, high = firm.turnaround_days
        if not low <= turnaround <= high:
            problems.append(
                f"SYN-010 {firm.code} has a turnaround of {turnaround} days"
            )
        fewest, most = getattr(settings.panel.defects, firm.defects)
        if not all(fewest <= int(str(v["defect_count"])) <= most for v in own):
            problems.append(f"SYN-008 {firm.code} has defects outside its profile")
    return problems


def _focus(data: BankData, settings: Settings) -> list[str]:
    focus = settings.portfolio.focus_firm
    cells = {(cell.district, cell.property_type) for cell in focus.cells}
    places = {str(p["property_ref"]): p for p in data.properties}
    own = [
        places[str(v["property_ref"])]
        for v in data.valuations
        if v["status"] == "current" and v["firm_code"] == focus.code
    ]
    inside = sum((p["district"], p["property_type"]) in cells for p in own)
    problems = _near(focus.code, len(own), len(data.properties), focus.share)
    if inside * 2 <= len(own):
        problems.append(f"SYN-010 {focus.code} is not concentrated in its cells")
    return problems


def concentrated_groups(data: BankData, settings: Settings) -> dict[str, str]:
    """Groups with several properties and one firm above the limit (GV-02)."""
    current = by_property(data, "current")
    members: dict[str, list[Record]] = {}
    for loan in data.loans:
        found = current[str(loan["property_ref"])][0]
        members.setdefault(str(loan["group_ref"]), []).append(found)
    result = {}
    for group, valuations in members.items():
        totals: dict[str, Decimal] = {}
        for item in valuations:
            firm = str(item["firm_code"])
            totals[firm] = totals.get(firm, Decimal(0)) + number(
                item, "market_value_qar"
            )
        top = max(totals, key=lambda firm: totals[firm])
        limit = settings.portfolio.limits.group_concentration * sum(totals.values())
        if len(valuations) > 1 and totals[top] > limit:
            result[group] = top
    return result


def _groups(data: BankData, settings: Settings) -> list[str]:
    found = sorted(concentrated_groups(data, settings).values())
    wanted = sorted(settings.portfolio.concentrated_group_firms)
    if found != wanted:
        return [f"SYN-010 groups with one firm above the limit: {found}, not {wanted}"]
    return []


def _large_loans(data: BankData, settings: Settings) -> list[str]:
    limits = settings.portfolio.limits
    second = by_property(data, "second")
    edge = add_months(
        settings.market.demo_today, -limits.second_valuation_max_age_months
    )
    count = 0
    for loan in data.loans:
        found = second.get(str(loan["property_ref"]), [])
        recent = any(day(v, "valuation_date") >= edge for v in found)
        large = number(loan, "outstanding_qar") > limits.dual_valuation_threshold_qar
        count += large and not recent
    if count < settings.portfolio.min_large_loans_without_second:
        return [f"SYN-010 only {count} large loans without a second valuation"]
    return []
