"""The market evidence behind a valuation: peer medians and the quarterly index."""

from bisect import bisect_left
from datetime import date
from decimal import Decimal
from statistics import median

from synthetic.calendar import Quarter, add_months, full_quarters
from synthetic.checks import quarter_medians
from synthetic.market import Sale
from synthetic.settings import MarketSettings

LOOKBACK_MONTHS = 12  # CVA-SPEC.md FR-4-1


class Market:
    """Read-only view of the clean sales."""

    def __init__(self, sales: list[Sale], settings: MarketSettings) -> None:
        self._medians = quarter_medians(sales)
        self._full = full_quarters(settings.period_start, settings.period_end)
        self._rows: dict[tuple[str, str], list[tuple[date, Decimal]]] = {}
        for sale in sales:
            if sale.clean:
                key = (sale.district, sale.property_type)
                self._rows.setdefault(key, []).append((sale.week.end, sale.rate))
        for rows in self._rows.values():
            rows.sort()

    def peer_median(self, district: str, kind: str, day: date) -> Decimal:
        """Median rate of the bulletins that ended in the 12 months before a day."""
        rows = self._rows[district, kind]
        low = bisect_left(rows, (add_months(day, -LOOKBACK_MONTHS), Decimal(0)))
        high = bisect_left(rows, (day, Decimal(0)))
        return median(rate for _, rate in rows[low:high])

    def index(self, district: str, kind: str, day: date) -> Decimal:
        """The quarter's median; an incomplete quarter uses the nearest full one."""
        quarter = min(max(Quarter.of(day), self._full[0]), self._full[-1])
        return self._medians[district, kind, quarter]
