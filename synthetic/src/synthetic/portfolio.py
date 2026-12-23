"""SYN-009, SYN-011: properties, the firm of each valuation, and borrower groups."""

import random
from dataclasses import dataclass
from decimal import Decimal

from synthetic.bank_settings import PropertyKind, Report, Settings
from synthetic.seed import share_out, stream


@dataclass(frozen=True)
class Property:
    ref: str
    district: str
    property_type: str
    plot_area: Decimal | None
    bua: Decimal | None
    unit_area: Decimal | None
    plot_no: str
    pin: str
    report: Report | None = None

    def area(self, basis: str) -> Decimal:
        areas = {"plot": self.plot_area, "bua": self.bua, "unit": self.unit_area}
        area = areas[basis]
        if area is None:
            raise ValueError(f"{self.ref} has no {basis} area")
        return area


def make_properties(settings: Settings) -> list[Property]:
    """The report properties and the others, in one mixed order."""
    rng = stream(settings.market.seed, "portfolio/properties")
    reports = settings.reports.reports
    total = settings.portfolio.properties - len(reports)
    kinds = settings.portfolio.property_types
    districts = settings.market.districts
    plan: list[Report | tuple[str, PropertyKind]] = list(reports)
    counts = share_out(total, [Decimal(kind.weight) for kind in kinds])
    for kind, count in zip(kinds, counts, strict=True):
        split = share_out(count, [Decimal(district.weight) for district in districts])
        for district, number in zip(districts, split, strict=True):
            plan += [(district.name, kind)] * number
    rng.shuffle(plan)
    numbers = rng.sample(range(10_000_000, 99_999_999), 2 * len(plan))
    return [
        _property(rng, f"P-{i:05}", item, str(numbers[2 * i]), str(numbers[2 * i + 1]))
        for i, item in enumerate(plan)
    ]


def _property(
    rng: random.Random,
    ref: str,
    item: Report | tuple[str, PropertyKind],
    plot_no: str,
    pin: str,
) -> Property:
    def fixed(area: int | None) -> Decimal | None:
        return None if area is None else Decimal(area)

    def drawn(limits: list[int] | None) -> Decimal | None:
        return None if limits is None else Decimal(rng.randint(*limits))

    if isinstance(item, Report):
        areas = (fixed(item.plot), fixed(item.bua), fixed(item.unit))
        return Property(
            ref, item.district, item.property_type, *areas, plot_no, pin, item
        )
    district, kind = item
    areas = (drawn(kind.plot), drawn(kind.bua), drawn(kind.unit))
    return Property(ref, district, kind.name, *areas, plot_no, pin)


def rough_value(prop: Property, settings: Settings) -> Decimal:
    """Area x starting rate, only to put similar properties in one group."""
    kind = settings.portfolio.kind(prop.property_type)
    return prop.area(kind.basis) * base_rate(prop, settings)


def base_rate(prop: Property, settings: Settings) -> Decimal:
    """The configured rate; others follow the district's level."""
    district = settings.market.district(prop.district)
    rate = settings.portfolio.kind(prop.property_type).rate
    if rate is None:
        return Decimal(district.rates[prop.property_type])
    levels = [item.rates["residential_unit"] for item in settings.market.districts]
    average = Decimal(sum(levels)) / len(levels)
    return rate * district.rates["residential_unit"] / average


# --- the firm of each current valuation -----------------------------------------------


def assign_firms(properties: list[Property], settings: Settings) -> dict[str, str]:
    """Property ref -> firm. The focus firm (V03) gets its share, most in its cells."""
    rng = stream(settings.market.seed, "portfolio/firms")
    focus = settings.portfolio.focus_firm
    cells = {(cell.district, cell.property_type) for cell in focus.cells}
    firms = {p.ref: p.report.current.firm for p in properties if p.report}
    free = [p for p in properties if not p.report]
    inside = [p for p in free if (p.district, p.property_type) in cells]
    outside = [p for p in free if (p.district, p.property_type) not in cells]
    wanted = round(len(properties) * focus.share)
    in_focus = round(wanted * focus.in_focus)
    chosen = rng.sample(inside, in_focus) + rng.sample(outside, wanted - in_focus)
    firms |= {p.ref: focus.code for p in chosen}
    others = [f.code for f in settings.panel.firms if f.code != focus.code]
    rest = [p for p in free if p.ref not in firms]
    for number, prop in enumerate(rng.sample(rest, len(rest))):
        firms[prop.ref] = others[number % len(others)]
    return firms


# --- borrower groups ------------------------------------------------------------------


@dataclass(frozen=True)
class Groups:
    members: list[list[Property]]  # one list per group
    concentrated: dict[int, str]  # index of a planted GV-02 group -> its firm


def make_groups(
    properties: list[Property], firms: dict[str, str], settings: Settings
) -> Groups:
    """Group properties of similar value, then set the planted and the ordinary firms.

    Similar values matter: one very large property would put any firm above the limit.
    ``firms`` is changed in place.
    """
    rng = stream(settings.market.seed, "portfolio/groups")
    free = [p for p in properties if not p.report]
    free.sort(key=lambda p: (rough_value(p, settings), p.ref))
    reports = [p for p in properties if p.report]
    sizes = _sizes(rng, len(free), settings.portfolio.groups - len(reports), settings)
    members, start = [], 0
    for size in sizes:
        members.append(free[start : start + size])
        start += size
    members += [[prop] for prop in reports]
    rng.shuffle(members)
    concentrated = _concentrate(members, firms, settings)
    _spread_firms(rng, members, set(concentrated), firms, settings)
    return Groups(members, concentrated)


def _sizes(
    rng: random.Random, properties: int, groups: int, settings: Settings
) -> list[int]:
    """Group sizes that use every property in about the wanted number of groups."""
    extra = properties - groups
    sizes: list[int] = []
    while extra > 0:
        size = min(rng.choice(settings.portfolio.group_sizes), extra + 1)
        sizes.append(size)
        extra -= size - 1
    sizes += [1] * (groups - len(sizes))
    rng.shuffle(sizes)
    return sizes


def _concentrate(
    members: list[list[Property]], firms: dict[str, str], settings: Settings
) -> dict[int, str]:
    focus = settings.portfolio.focus_firm.code
    usable = [
        i
        for i, group in enumerate(members)
        if len(group) >= 3 and all(firms[p.ref] != focus for p in group)
    ]
    planted = dict(
        zip(usable, settings.portfolio.concentrated_group_firms, strict=False)
    )
    for index, firm in planted.items():
        firms.update({prop.ref: firm for prop in members[index]})
    return planted


def _spread_firms(
    rng: random.Random,
    members: list[list[Property]],
    planted: set[int],
    firms: dict[str, str],
    settings: Settings,
) -> None:
    """No other group with several properties may have one firm above the limit.

    A firm is swapped with that of a single-property group in the same kind of cell, so
    every firm keeps its number of valuations and V03 its focus.
    """
    margin = settings.portfolio.limits.group_concentration - Decimal("0.05")
    cells = {
        (cell.district, cell.property_type)
        for cell in settings.portfolio.focus_firm.cells
    }
    singles = [group[0] for group in members if len(group) == 1 and not group[0].report]
    rng.shuffle(singles)
    for index, group in enumerate(members):
        if len(group) == 1 or index in planted:
            continue
        while (top := _top_firm(group, firms, settings))[1] > margin:
            prop = next(p for p in group if firms[p.ref] == top[0])
            inside = (prop.district, prop.property_type) in cells
            other = next(
                p
                for p in singles
                if firms[p.ref] != top[0]
                and ((p.district, p.property_type) in cells) == inside
            )
            firms[prop.ref], firms[other.ref] = firms[other.ref], firms[prop.ref]


def _top_firm(
    group: list[Property], firms: dict[str, str], settings: Settings
) -> tuple[str, Decimal]:
    totals: dict[str, Decimal] = {}
    for prop in group:
        firm = firms[prop.ref]
        totals[firm] = totals.get(firm, Decimal(0)) + rough_value(prop, settings)
    top = max(totals, key=lambda firm: (totals[firm], firm))
    return top, totals[top] / sum(totals.values())
