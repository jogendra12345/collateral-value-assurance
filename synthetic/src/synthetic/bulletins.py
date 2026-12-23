"""SYN-005, SYN-006: the weekly bulletins, with every value as it is published."""

from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal

from synthetic.calendar import Week, whole_weeks
from synthetic.market import Sale
from synthetic.settings import MarketSettings

# Column names of the real bulletin (docs/data-sources.md, 2026 format).
TABLE_1 = (
    "No",
    "Encrypted Transaction Number",
    "Encrypted Parcel Number",
    "Registration Date",
    "Municipality Name",
    "District Name",
    "Property Type",
    "Property Type Municipality",
    "Area Square Meters",
    "Share Area",
    "Price Per Square Foot",
    "Price Per Square Meter",
    "Number Of Shares (2400)",
    "Share Value",
    "Property Value",
)
TABLE_2 = (
    "No",
    "Reference Transaction Number",
    "Reference Parcel Number",
    "Registration Date",
    "Municipality Name",
    "District Name",
    "Property Type",
    "Area Square Meters",
    "Price Per Square Meter",
    "Property Value",
)
TOTALS_1 = ("Area Square Meters", "Share Area", "Share Value", "Property Value")
TOTALS_2 = ("Property Value",)
SQM_PER_SQ_FT = Decimal("0.09290304")  # exact definition, CVA-SPEC.md FR-AD-3

Row = list[str]
Numbers = dict[str, Decimal | None]


@dataclass(frozen=True)
class Bulletin:
    week: Week
    table_1: list[Row]
    total_1: Row
    table_2: list[Row]
    total_2: Row
    planted: list[dict[str, str]]  # for the manifest only, never published

    @property
    def name(self) -> str:
        return f"en{self.week.start:%d-%m-%Y}_{self.week.end:%d-%m-%Y}"


def make_bulletins(sales: list[Sale], settings: MarketSettings) -> list[Bulletin]:
    by_week: dict[Week, list[Sale]] = {
        week: [] for week in whole_weeks(settings.period_start, settings.period_end)
    }
    for sale in sorted(sales, key=lambda sale: (sale.transaction, sale.parcel)):
        by_week[sale.week].append(sale)
    return [_bulletin(week, found, settings) for week, found in by_week.items()]


def _bulletin(week: Week, sales: list[Sale], settings: MarketSettings) -> Bulletin:
    commas = settings.comma_columns
    first = [sale for sale in sales if sale.table == 1]
    second = [sale for sale in sales if sale.table == 2]
    table_1, total_1 = _table(first, TABLE_1, TOTALS_1, commas.table_1, settings)
    table_2, total_2 = _table(second, TABLE_2, TOTALS_2, commas.table_2, settings)
    planted = [
        {"transaction": s.transaction, "parcel": s.parcel, "kind": s.error}
        for s in sales
        if s.error
    ]
    return Bulletin(week, table_1, total_1, table_2, total_2, planted)


def _table(
    sales: list[Sale],
    columns: tuple[str, ...],
    totalled: tuple[str, ...],
    commas: list[str],
    settings: MarketSettings,
) -> tuple[list[Row], Row]:
    def text(name: str, value: Decimal | None) -> str:
        if value is None:
            return ""
        return f"{value:,.0f}" if name in commas else f"{value:.0f}"

    rows = []
    totals = dict.fromkeys(totalled, Decimal(0))
    for number, sale in enumerate(sales, start=1):
        numbers = _numbers(sale)
        words = _words(sale, settings)
        for name in totalled:
            totals[name] += numbers[name] or 0
        published = {"No": str(number), **words}
        published |= {name: text(name, value) for name, value in numbers.items()}
        rows.append([published[name] for name in columns])
    return rows, [text(name, totals.get(name)) for name in columns]


def _words(sale: Sale, settings: MarketSettings) -> dict[str, str]:
    district = settings.district(sale.district)
    municipality = next(
        item for item in settings.municipalities if item.name == district.municipality
    )
    kind = "Encrypted" if sale.table == 1 else "Reference"
    misspelled = sale.error == "misspelled_district"
    unknown = sale.error == "unknown_label"
    return {
        f"{kind} Transaction Number": sale.transaction,
        f"{kind} Parcel Number": sale.parcel,
        "Registration Date": f"{sale.registered:%d/%m/%Y}",
        "Municipality Name": municipality.bulletin_name,
        "District Name": sale.detail if misspelled else district.bulletin_name,
        "Property Type": sale.detail if unknown else sale.label,
        "Property Type Municipality": sale.planning,
    }


def _whole(value: Decimal) -> Decimal:
    return value.quantize(Decimal(1), ROUND_HALF_UP)


def _numbers(sale: Sale) -> Numbers:
    """The published whole numbers. The price per sqm uses the unrounded area."""
    area = Decimal(sale.detail) if sale.error == "area_outlier" else sale.area
    value = Decimal(0) if sale.error == "zero_value" else sale.value
    share = Decimal(sale.shares_sold) / sale.shares_total
    rate = value / area
    missing = sale.error == "missing_area"
    return {
        "Area Square Meters": None if missing else _whole(area),
        "Share Area": None if missing else _whole(area * share),
        "Price Per Square Foot": _whole(rate * SQM_PER_SQ_FT),
        "Price Per Square Meter": _whole(rate),
        "Number Of Shares (2400)": Decimal(sale.shares_sold),
        "Share Value": _whole(value * share),
        "Property Value": _whole(value),
    }
