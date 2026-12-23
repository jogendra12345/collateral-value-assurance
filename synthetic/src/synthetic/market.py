"""SYN-003 to SYN-006: the property sales behind the weekly bulletins."""

import random
from collections import Counter
from dataclasses import dataclass, replace
from datetime import date
from decimal import ROUND_HALF_UP, Decimal

from synthetic.calendar import Quarter, Week, whole_weeks
from synthetic.seed import between, even_normals, share_out, stream
from synthetic.settings import District, MarketSettings, PropertyType

Cell = tuple[str, str]  # district, property type
_CENT = Decimal("0.01")
_HEX = "0123456789ABCDEF"
# Lengths after the prefix, as in the real bulletin (docs/data-sources.md).
_NUMBER_LENGTHS = {1: (16, 12), 2: (13, 9)}


@dataclass(frozen=True)
class Sale:
    """One bulletin row; area and value are the whole property, before any error."""

    week: Week
    registered: date
    transaction: str
    parcel: str
    district: str
    property_type: str
    table: int
    label: str
    planning: str
    area: Decimal
    value: Decimal
    shares_sold: int
    shares_total: int
    error: str | None = None
    detail: str = ""  # the wrong text or area that is published because of the error

    @property
    def partial(self) -> bool:
        return self.shares_sold < self.shares_total

    @property
    def clean(self) -> bool:
        return self.error is None and not self.partial

    @property
    def rate(self) -> Decimal:
        return self.value / self.area


@dataclass
class _Slot:
    """A row before it has an area and a price."""

    cell: Cell
    week: Week
    partial: bool = False
    error: str | None = None


def make_sales(settings: MarketSettings) -> list[Sale]:
    """Every bulletin row, in bulletin order, with the planted errors."""
    slots = _place_rows(settings)
    _choose_partial(slots, settings)
    _choose_errors(slots, settings)
    sales = _add_details(_price(slots, settings), settings)
    sales = _join_parcels(sales, settings)
    sales += _duplicates(sales, settings)
    return sorted(sales, key=lambda sale: (sale.week, sale.table))


# --- how many rows, and where ---------------------------------------------------------


def _place_rows(settings: MarketSettings) -> list[_Slot]:
    rng = stream(settings.seed, "sales/places")
    weeks = whole_weeks(settings.period_start, settings.period_end)
    quarters = sorted({week.quarter for week in weeks})
    in_quarter = {q: [week for week in weeks if week.quarter == q] for q in quarters}
    base = settings.rows - _error_count(settings, "duplicate")
    totals = share_out(base, [Decimal(len(in_quarter[q])) for q in quarters])
    longest = max(len(found) for found in in_quarter.values())
    slots = []
    for quarter, total in zip(quarters, totals, strict=True):
        found = in_quarter[quarter]
        scale = min(Decimal(1), Decimal(len(found)) / (longest - 1))
        for cell, count in _cell_counts(settings, total, scale).items():
            slots += [_Slot(cell, week) for week in _spread(rng, found, count)]
    return slots


def _cell_counts(
    settings: MarketSettings, total: int, scale: Decimal
) -> dict[Cell, int]:
    """The floor for each benchmark cell; the rest by weight over all cells."""
    floor = int(settings.planned_rows_per_quarter * scale)
    counts = dict.fromkeys(settings.benchmark_cells(), floor)
    cells = [(d, t) for d in settings.districts for t in settings.property_types]
    left = total - sum(counts.values())
    if left < 0:
        raise ValueError("rows is too low for planned_rows_per_quarter")
    extra = share_out(left, [Decimal(d.weight * t.weight) for d, t in cells])
    for (district, kind), more in zip(cells, extra, strict=True):
        cell = (district.name, kind.name)
        counts[cell] = counts.get(cell, 0) + more
    return counts


def _spread(rng: random.Random, weeks: list[Week], count: int) -> list[Week]:
    whole, rest = divmod(count, len(weeks))
    return weeks * whole + rng.sample(weeks, rest)


# --- which rows are partial sales or errors -------------------------------------------


def _error_count(settings: MarketSettings, kind: str) -> int:
    rate: Decimal = getattr(settings.errors, kind)
    return int((settings.rows * rate).to_integral_value(ROUND_HALF_UP))


def _choose(
    slots: list[_Slot], candidates: list[_Slot], count: int, minimum: int
) -> list[_Slot]:
    """Take the first candidates whose cell keeps more clean rows than the minimum."""
    clean = Counter(
        (slot.cell, slot.week.quarter)
        for slot in slots
        if not slot.partial and not slot.error
    )
    taken: list[_Slot] = []
    for slot in candidates:
        if len(taken) == count:
            break
        key = (slot.cell, slot.week.quarter)
        if slot.partial or slot.error or clean[key] <= minimum:
            continue
        clean[key] -= 1
        taken.append(slot)
    if len(taken) < count:
        raise ValueError("too few rows for the planted errors and partial sales")
    return taken


def _choose_partial(slots: list[_Slot], settings: MarketSettings) -> None:
    rng = stream(settings.seed, "sales/partial")
    table_1 = [
        slot for slot in slots if settings.property_type(slot.cell[1]).table == 1
    ]
    count = round(len(table_1) * settings.partial_share)
    mixed = rng.sample(table_1, len(table_1))
    for slot in _choose(slots, mixed, count, settings.min_clean_rows_per_quarter):
        slot.partial = True


def _choose_errors(slots: list[_Slot], settings: MarketSettings) -> None:
    rng = stream(settings.seed, "sales/errors")
    for kind in type(settings.errors).model_fields:
        if kind == "duplicate":
            continue
        mixed = rng.sample(slots, len(slots))
        count = _error_count(settings, kind)
        for slot in _choose(slots, mixed, count, settings.min_clean_rows_per_quarter):
            slot.error = kind


# --- prices ---------------------------------------------------------------------------


def median_rates(settings: MarketSettings) -> dict[tuple[str, str, Quarter], Decimal]:
    """The configured trend: the underlying median rate of each cell in each quarter."""
    first = Quarter.of(settings.period_start)
    last = Quarter.of(settings.period_end)
    base = Quarter.parse(settings.trend.base_quarter)
    end = Quarter.parse(settings.trend.end_quarter)
    step_max = settings.trend.quarterly_step_max
    falls = {(f.district, f.property_type): f.fall for f in settings.trend.falls}
    rates = {}
    for district in settings.districts:
        for kind, start_rate in district.rates.items():
            rng = stream(settings.seed, f"sales/trend/{district.name}/{kind}")
            rate, quarter = Decimal(start_rate), first
            step_down = (
                falls.get((district.name, kind), Decimal(0)) / settings.trend.quarters
            )
            at_base = rate
            while quarter <= last:
                if quarter <= base:
                    rate *= 1 + between(rng, -step_max, step_max, 5)
                    at_base = rate
                elif quarter <= end and step_down:
                    rate -= at_base * step_down
                elif quarter <= end:
                    rate *= 1 + between(rng, -step_max, step_max, 5)
                rates[district.name, kind, quarter] = rate
                quarter = quarter.plus(1)
    return rates


def _price(slots: list[_Slot], settings: MarketSettings) -> list[tuple[_Slot, Sale]]:
    rng = stream(settings.seed, "sales/prices")
    medians = median_rates(settings)
    groups: dict[tuple[Cell, Quarter, bool], list[_Slot]] = {}
    for slot in slots:
        clean = not slot.partial and not slot.error
        groups.setdefault((slot.cell, slot.week.quarter, clean), []).append(slot)
    priced = []
    used: set[str] = set()
    for (cell, quarter, _), members in groups.items():
        district, kind = settings.district(cell[0]), settings.property_type(cell[1])
        draws = even_normals(rng, len(members))
        for slot, draw in zip(members, draws, strict=True):
            rate = medians[*cell, quarter] * (settings.sigma * draw).exp()
            priced.append(
                (slot, _sale(rng, slot, district, kind, rate, settings, used))
            )
    return priced


def _sale(
    rng: random.Random,
    slot: _Slot,
    district: District,
    kind: PropertyType,
    rate: Decimal,
    settings: MarketSettings,
    used: set[str],
) -> Sale:
    area = between(rng, Decimal(kind.area[0]), Decimal(kind.area[1]), 2).quantize(_CENT)
    unit = Decimal(settings.value_rounding)
    value = (rate * area / unit).to_integral_value(ROUND_HALF_UP) * unit
    total = settings.shares_total
    long, short = _NUMBER_LENGTHS[kind.table]
    return Sale(
        week=slot.week,
        registered=rng.choice(slot.week.sale_days()),
        transaction="TN" + _number(rng, long, used),
        parcel=("PN" if kind.table == 1 else "FN") + _number(rng, short, used),
        district=district.name,
        property_type=kind.name,
        table=kind.table,
        label=rng.choice(kind.labels),
        planning=rng.choice(kind.planning) if kind.planning else "",
        area=area,
        value=value,
        shares_sold=rng.randint(settings.min_shares_sold, total - 1)
        if slot.partial
        else total,
        shares_total=total,
        error=slot.error,
    )


def _number(rng: random.Random, length: int, used: set[str]) -> str:
    while True:
        text = "".join(rng.choice(_HEX) for _ in range(length))
        if text not in used:
            used.add(text)
            return text


# --- errors, several parcels, duplicates ----------------------------------------------


def _add_details(
    priced: list[tuple[_Slot, Sale]], settings: MarketSettings
) -> list[Sale]:
    rng = stream(settings.seed, "sales/error-details")
    return [_with_detail(rng, sale, settings) for _, sale in priced]


def _with_detail(rng: random.Random, sale: Sale, settings: MarketSettings) -> Sale:
    if sale.error == "misspelled_district":
        return replace(
            sale, detail=rng.choice(settings.district(sale.district).misspellings)
        )
    if sale.error == "unknown_label":
        return replace(sale, detail=rng.choice(settings.unknown_labels))
    if sale.error == "area_outlier":
        factor = Decimal(settings.outlier_factor)
        wrong = sale.area * factor if rng.random() < 0.5 else sale.area / factor
        return replace(sale, detail=str(wrong.quantize(_CENT)))
    return sale


def _join_parcels(sales: list[Sale], settings: MarketSettings) -> list[Sale]:
    """Give some sales of one district, type and week one transaction and date."""
    rng = stream(settings.seed, "sales/parcels")
    buckets: dict[tuple[Week, Cell], list[int]] = {}
    for index, sale in enumerate(sales):
        if sale.clean:
            key = (sale.week, (sale.district, sale.property_type))
            buckets.setdefault(key, []).append(index)
    keys = list(buckets)
    rng.shuffle(keys)
    result = list(sales)
    transactions, joined = len(sales), 0
    for key in keys:
        if joined >= transactions * settings.multi_parcel_share:
            return result
        size = rng.choice(settings.parcels_per_transaction)
        if len(buckets[key]) < size:
            continue
        first, *others = buckets[key][:size]
        for index in others:
            result[index] = replace(
                result[index],
                transaction=result[first].transaction,
                registered=result[first].registered,
            )
        transactions -= size - 1
        joined += 1
    raise ValueError("too few sales for multi_parcel_share")


def _duplicates(sales: list[Sale], settings: MarketSettings) -> list[Sale]:
    """Copies of clean rows, in the same or the next bulletin."""
    rng = stream(settings.seed, "sales/duplicates")
    weeks = whole_weeks(settings.period_start, settings.period_end)
    following = dict(zip(weeks, weeks[1:], strict=False))
    clean = [sale for sale in sales if sale.clean]
    return [
        replace(
            sale,
            error="duplicate",
            week=following.get(sale.week, sale.week)
            if rng.random() < 0.5
            else sale.week,
        )
        for sale in rng.sample(clean, _error_count(settings, "duplicate"))
    ]
