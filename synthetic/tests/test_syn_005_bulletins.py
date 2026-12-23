from collections import Counter
from dataclasses import replace
from datetime import date
from decimal import Decimal

from synthetic.bulletins import TABLE_1, TABLE_2, Bulletin, make_bulletins
from synthetic.calendar import Week
from synthetic.market import Sale
from synthetic.settings import MarketSettings

WEEK = Week(date(2026, 11, 22))


def sale(**changes: object) -> Sale:
    """The partial sale of docs/data-sources.md, row 5 of table 1."""
    base = Sale(
        week=WEEK, registered=date(2026, 11, 24), transaction="TN29E130DFC7AB7100",
        parcel="PNA71B14D24D25", district="Al Wakra", property_type="residence",
        table=1, label="House", planning="Commercial",
        area=Decimal("708.00"), value=Decimal(7000000),
        shares_sold=1927, shares_total=2400,
    )  # fmt: skip
    return replace(base, **changes)  # type: ignore[arg-type]


def one(market: MarketSettings, *sales: Sale) -> Bulletin:
    return next(b for b in make_bulletins(list(sales), market) if b.week == WEEK)


def test_syn_005_260_bulletins_hold_every_sale(
    bulletins: list[Bulletin], sales: list[Sale]
) -> None:
    assert len(bulletins) == 260
    assert sum(len(b.table_1) + len(b.table_2) for b in bulletins) == len(sales)
    assert bulletins[0].name == "en05-12-2021_09-12-2021"


def test_syn_005_partial_sale_is_published_like_the_real_row(
    market: MarketSettings,
) -> None:
    row = one(market, sale()).table_1[0]
    assert dict(zip(TABLE_1, row, strict=True)) == {
        "No": "1",
        "Encrypted Transaction Number": "TN29E130DFC7AB7100",
        "Encrypted Parcel Number": "PNA71B14D24D25",
        "Registration Date": "24/11/2026",
        "Municipality Name": "Al Wakra Municipality",
        "District Name": "Al Wakra",
        "Property Type": "House",
        "Property Type Municipality": "Commercial",
        "Area Square Meters": "708",
        "Share Area": "568",
        "Price Per Square Foot": "919",
        "Price Per Square Meter": "9887",
        "Number Of Shares (2400)": "1,927",
        "Share Value": "5,620,417",
        "Property Value": "7,000,000",
    }


def test_syn_005_residential_units_are_in_table_2(market: MarketSettings) -> None:
    unit = sale(
        table=2, property_type="residential_unit", label="Residential Unit",
        district="The Pearl", shares_sold=2400,
        area=Decimal("342.27"), value=Decimal(8650000),
    )  # fmt: skip
    found = one(market, unit)
    assert found.table_1 == []
    row = dict(zip(TABLE_2, found.table_2[0], strict=True))
    assert row["Area Square Meters"] == "342"
    assert row["Price Per Square Meter"] == "25,272"  # from the unrounded area
    assert row["District Name"] == "The Pearl Island"


def test_syn_005_totals_skip_missing_values(market: MarketSettings) -> None:
    whole = sale(
        shares_sold=2400, area=Decimal(500), value=Decimal(1000000), parcel="PN2"
    )
    missing = replace(whole, error="missing_area", parcel="PN3")
    found = one(market, sale(), whole, missing)
    totals = dict(zip(TABLE_1, found.total_1, strict=True))
    assert totals["Area Square Meters"] == "1208"
    assert totals["Share Area"] == "1068"
    assert totals["Property Value"] == "9,000,000"
    assert {name for name, text in totals.items() if text} == {
        "Area Square Meters", "Share Area", "Share Value", "Property Value",
    }  # fmt: skip


def test_syn_006_each_error_is_visible_in_its_row(market: MarketSettings) -> None:
    def row(**changes: object) -> dict[str, str]:
        published = one(market, sale(shares_sold=2400, **changes)).table_1[0]
        return dict(zip(TABLE_1, published, strict=True))

    assert row(error="missing_area")["Area Square Meters"] == ""
    assert row(error="zero_value")["Property Value"] == "0"
    wrong = row(error="misspelled_district", detail="Al Wakraa")
    assert wrong["District Name"] == "Al Wakraa"
    assert (
        row(error="unknown_label", detail="Farm House")["Property Type"] == "Farm House"
    )
    outlier = row(error="area_outlier", detail="7080.00")
    assert (outlier["Area Square Meters"], outlier["Property Value"]) == (
        "7080",
        "7,000,000",
    )
    assert outlier["Price Per Square Meter"] == "989"


def test_syn_006_error_counts(sales: list[Sale]) -> None:
    counts = Counter(sale.error for sale in sales if sale.error)
    assert counts == {
        "duplicate": 250, "missing_area": 125, "zero_value": 75,
        "misspelled_district": 125, "area_outlier": 50, "unknown_label": 25,
    }  # fmt: skip


def test_syn_006_duplicate_repeats_the_numbers_in_the_same_or_next_bulletin(
    sales: list[Sale],
) -> None:
    originals = {(s.transaction, s.parcel): s for s in sales if s.error != "duplicate"}
    pairs = [
        (copy, originals[copy.transaction, copy.parcel])
        for copy in sales
        if copy.error == "duplicate"
    ]
    assert {(c.week.start - o.week.start).days for c, o in pairs} == {0, 7}
    assert all(copy.value == original.value for copy, original in pairs)


def test_syn_005_parcels_of_one_transaction_share_date_and_bulletin(
    sales: list[Sale],
) -> None:
    groups: dict[str, list[Sale]] = {}
    for item in sales:
        if item.error != "duplicate":
            groups.setdefault(item.transaction, []).append(item)
    several = [group for group in groups.values() if len(group) > 1]
    assert abs(Decimal(len(several)) / len(groups) - Decimal("0.03")) < Decimal("0.001")
    for group in several:
        assert len({(item.week, item.registered, item.district) for item in group}) == 1
        assert len({item.parcel for item in group}) == len(group)
