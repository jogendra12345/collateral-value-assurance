"""SYN-002: the settings of the valuer panel, the portfolio and the demo reports."""

from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import Annotated, Literal

from pydantic import Field

from synthetic.settings import (
    Basis,
    MarketSettings,
    Positive,
    SettingsError,
    Share,
    Strict,
    Text,
    load,
    load_market,
)

NotNegative = Annotated[int, Field(ge=0)]
Pair = Annotated[list[NotNegative], Field(min_length=2, max_length=2)]
SharePair = Annotated[list[Decimal], Field(min_length=2, max_length=2)]
FirmCode = Annotated[str, Field(pattern=r"^V\d{2}$")]


class NameCheck(Strict):
    searched_on: date
    result: Literal["no match"]


class Firm(Strict):
    code: FirmCode
    name: Text
    deviation_mean: Decimal
    deviation_sigma: Share
    turnaround_days: Pair
    defects: Literal["low", "high"]
    panel_expiry: date
    rics_regulated: bool
    name_check: NameCheck


class Defects(Strict):
    low: Pair
    high: Pair


class PanelSettings(Strict):
    defects: Defects
    valuers_per_firm: Positive
    valuer_registration_expiry: date
    firms: list[Firm]


class PropertyKind(Strict):
    name: Text
    weight: Positive
    plot: Pair | None
    bua: Pair | None
    unit: Pair | None
    basis: Basis
    rate: Positive | None
    approach: Text
    method: Text


class Current(Strict):
    max_age_months: Positive
    older_than_months: Positive
    older_share: Share


class Previous(Strict):
    share: Share
    gap_months: Pair
    same_firm_chains: NotNegative


class Second(Strict):
    share: Share
    within_days: Positive


class CellName(Strict):
    district: Text
    property_type: Text


class FocusFirm(Strict):
    code: FirmCode
    share: Share
    in_focus: Share
    cells: list[CellName]


class LoanSettings(Strict):
    outstanding_to_value: SharePair
    origination_to_current: SharePair
    origination_months_before: Pair
    purposes: list[Text]
    borrower_categories: list[Text]


class Limits(Strict):
    max_consecutive_same_firm: Positive
    group_concentration: Share
    dual_valuation_threshold_qar: Positive
    second_valuation_max_age_months: Positive
    variance: Share
    deviation: Share


class PortfolioSettings(Strict):
    properties: Positive
    groups: Positive
    groups_tolerance: NotNegative
    group_sizes: list[Annotated[int, Field(ge=2, le=15)]]
    as_of_date: date
    value_rounding: Positive
    property_types: list[PropertyKind]
    current: Current
    previous: Previous
    second: Second
    min_history_months: Positive
    focus_firm: FocusFirm
    concentrated_group_firms: Annotated[list[FirmCode], Field(min_length=2)]
    min_large_loans_without_second: NotNegative
    loans: LoanSettings
    limits: Limits

    def kind(self, name: str) -> PropertyKind:
        return next(item for item in self.property_types if item.name == name)


class ReportCurrent(Strict):
    firm: FirmCode
    valuation_date: date
    deviation: Decimal


class Report(Strict):
    id: Annotated[str, Field(pattern=r"^R[1-8]$")]
    property_type: Text
    district: Text
    firm: FirmCode
    valuation_date: date
    report_date: date
    deviation: Decimal
    plot: Positive | None
    bua: Positive | None
    unit: Positive | None
    outstanding: Positive
    current: ReportCurrent
    previous_same_firm: NotNegative
    second: bool
    planted: list[Literal["GV-01", "GV-03", "VR-01", "VR-02", "BM-01"]]


class ReportSettings(Strict):
    second_valuation_gap: Share
    reports: Annotated[list[Report], Field(min_length=8, max_length=8)]


@dataclass(frozen=True)
class Settings:
    market: MarketSettings
    panel: PanelSettings
    portfolio: PortfolioSettings
    reports: ReportSettings

    def firm(self, code: str) -> Firm:
        return next(firm for firm in self.panel.firms if firm.code == code)


def load_settings(folder: Path) -> Settings:
    settings = Settings(
        market=load_market(folder),
        panel=load(PanelSettings, folder / "valuers.yaml"),
        portfolio=load(PortfolioSettings, folder / "portfolio.yaml"),
        reports=load(ReportSettings, folder / "reports.yaml"),
    )
    _check_names(settings)
    return settings


def _check_names(settings: Settings) -> None:
    firms = {firm.code for firm in settings.panel.firms}
    districts = {item.name for item in settings.market.districts}
    kinds = {item.name for item in settings.portfolio.property_types}
    focus = settings.portfolio.focus_firm
    reports = settings.reports.reports
    used_firms = {focus.code, *settings.portfolio.concentrated_group_firms}
    used_firms |= {r.firm for r in reports} | {r.current.firm for r in reports}
    used_districts = {r.district for r in reports} | {c.district for c in focus.cells}
    used_kinds = {r.property_type for r in reports}
    used_kinds |= {cell.property_type for cell in focus.cells}
    for what, used, known in (
        ("firm", used_firms, firms),
        ("district", used_districts, districts),
        ("property type", used_kinds, kinds),
    ):
        if used - known:
            raise SettingsError(f"unknown {what}: {', '.join(sorted(used - known))}")
    if len({r.id for r in reports}) != len(reports):
        raise SettingsError("reports.yaml: a report id repeats")
