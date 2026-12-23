"""SYN-012: the rules, checked again on the finished data.

Each check returns the broken rules it found.
"""

from collections import Counter
from decimal import Decimal
from statistics import median

from synthetic.calendar import Quarter, full_quarters
from synthetic.market import Sale
from synthetic.settings import MarketSettings

Medians = dict[tuple[str, str, Quarter], Decimal]


def quarter_medians(sales: list[Sale]) -> Medians:
    """The median rate of the clean rows of each cell and quarter."""
    rates: dict[tuple[str, str, Quarter], list[Decimal]] = {}
    for sale in sales:
        if sale.clean:
            key = (sale.district, sale.property_type, Quarter.of(sale.registered))
            rates.setdefault(key, []).append(sale.rate)
    return {key: median(found) for key, found in rates.items()}


def market_problems(sales: list[Sale], settings: MarketSettings) -> list[str]:
    return [
        *_volume(sales, settings),
        *_cells(sales, settings),
        *_trends(sales, settings),
        *_errors(sales, settings),
        *_shares(sales, settings),
    ]


def _volume(sales: list[Sale], settings: MarketSettings) -> list[str]:
    if abs(len(sales) - settings.rows) > settings.rows_tolerance:
        return [f"SYN-003 {len(sales)} rows, expected about {settings.rows}"]
    return []


def _cells(sales: list[Sale], settings: MarketSettings) -> list[str]:
    clean = [sale for sale in sales if sale.clean]
    by_day = Counter(
        (s.district, s.property_type, Quarter.of(s.registered)) for s in clean
    )
    by_week = Counter((s.district, s.property_type, s.week.quarter) for s in clean)
    found = []
    for district, kind in settings.benchmark_cells():
        for quarter in full_quarters(settings.period_start, settings.period_end):
            count = min(
                by_day[district, kind, quarter], by_week[district, kind, quarter]
            )
            if count < settings.min_clean_rows_per_quarter:
                found.append(
                    f"SYN-003 {district} {kind} {quarter} has {count} clean rows"
                )
    return found


def _trends(sales: list[Sale], settings: MarketSettings) -> list[str]:
    trend = settings.trend
    base, end = Quarter.parse(trend.base_quarter), Quarter.parse(trend.end_quarter)
    falling = {(fall.district, fall.property_type) for fall in trend.falls}
    medians = quarter_medians(sales)
    first = full_quarters(settings.period_start, settings.period_end)[0]
    found = []
    for cell in settings.benchmark_cells():
        quarter = first.plus(trend.quarters)
        while quarter <= end:
            now, before = (
                medians.get((*cell, quarter)),
                medians.get((*cell, quarter.plus(-trend.quarters))),
            )
            low, high = -trend.stable_limit, trend.stable_limit
            if cell in falling and quarter == end:
                low, high = -trend.fall_max, -trend.fall_min
            skipped = cell in falling and base < quarter < end
            if now and before and not skipped and not low <= now / before - 1 <= high:
                change = (now / before - 1) * 100
                found.append(
                    f"SYN-004 {' '.join(cell)} changes {change:.1f}% to {quarter}"
                )
            quarter = quarter.plus(1)
    return found


def _errors(sales: list[Sale], settings: MarketSettings) -> list[str]:
    counts = Counter(sale.error for sale in sales)
    found = []
    for kind in type(settings.errors).model_fields:
        wanted = settings.rows * getattr(settings.errors, kind)
        if abs(counts[kind] - wanted) > Decimal("0.5"):
            found.append(f"SYN-006 {counts[kind]} rows with {kind}, expected {wanted}")
    keys = Counter((s.transaction, s.parcel) for s in sales if s.error != "duplicate")
    if keys and max(keys.values()) > 1:
        found.append(
            "SYN-006 a transaction and parcel repeat without being a planted duplicate"
        )
    return found


def _shares(sales: list[Sale], settings: MarketSettings) -> list[str]:
    """SYN-005: "about" 3% and 5%, within a tenth of the share itself."""
    originals = [sale for sale in sales if sale.error != "duplicate"]
    parcels = Counter(sale.transaction for sale in originals)
    several = Decimal(sum(count > 1 for count in parcels.values())) / len(parcels)
    table_1 = [sale for sale in originals if sale.table == 1]
    partial = Decimal(sum(sale.partial for sale in table_1)) / len(table_1)
    found = []
    for name, share, wanted in (
        ("several parcels", several, settings.multi_parcel_share),
        ("partial shares", partial, settings.partial_share),
    ):
        if abs(share - wanted) > wanted / 10:
            found.append(f"SYN-005 {share:.3f} of sales have {name}, expected {wanted}")
    return found
