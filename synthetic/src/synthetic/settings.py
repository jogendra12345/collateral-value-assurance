"""SYN-002: the generator's settings, validated strictly."""

import json
from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import Annotated, Literal, Self

import yaml
from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator

Share = Annotated[Decimal, Field(ge=0, le=1)]
Positive = Annotated[int, Field(gt=0)]
Text = Annotated[str, Field(min_length=1)]
QuarterText = Annotated[str, Field(pattern=r"^\d{4}Q[1-4]$")]
Basis = Literal["plot", "bua", "unit"]


class SettingsError(Exception):
    """A setting is missing, unknown or out of range."""


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class Municipality(Strict):
    name: Text
    bulletin_name: Text


class District(Strict):
    name: Text
    municipality: Text
    bulletin_name: Text
    misspellings: Annotated[list[Text], Field(min_length=1)]
    weight: Positive
    rates: dict[str, Positive]


class PropertyType(Strict):
    name: Text
    table: Literal[1, 2]
    basis: Basis
    benchmark: bool
    weight: Positive
    area: Annotated[list[Positive], Field(min_length=2, max_length=2)]
    labels: Annotated[list[Text], Field(min_length=1)]
    planning: list[Text]


class Fall(Strict):
    district: Text
    property_type: Text
    fall: Share


class Trend(Strict):
    quarters: Positive
    base_quarter: QuarterText
    end_quarter: QuarterText
    stable_limit: Share
    fall_min: Share
    fall_max: Share
    quarterly_step_max: Share
    falls: list[Fall]


class ErrorRates(Strict):
    duplicate: Share
    missing_area: Share
    zero_value: Share
    misspelled_district: Share
    area_outlier: Share
    unknown_label: Share


class CommaColumns(Strict):
    table_1: list[Text]
    table_2: list[Text]


class MarketSettings(Strict):
    seed: Annotated[int, Field(ge=0)]
    demo_today: date
    period_start: date
    period_end: date
    rows: Positive
    rows_tolerance: Annotated[int, Field(ge=0)]
    min_clean_rows_per_quarter: Positive
    planned_rows_per_quarter: Positive
    sigma: Share
    trend: Trend
    multi_parcel_share: Share
    parcels_per_transaction: Annotated[
        list[Annotated[int, Field(ge=2)]], Field(min_length=1)
    ]
    partial_share: Share
    shares_total: Positive
    min_shares_sold: Positive
    value_rounding: Positive
    errors: ErrorRates
    outlier_factor: Annotated[int, Field(ge=2)]
    unknown_labels: Annotated[list[Text], Field(min_length=1)]
    municipalities: list[Municipality]
    districts: list[District]
    property_types: list[PropertyType]
    comma_columns: CommaColumns

    @model_validator(mode="after")
    def check_names(self) -> Self:
        municipalities = {item.name for item in self.municipalities}
        types = {item.name for item in self.property_types}
        for district in self.districts:
            if district.municipality not in municipalities:
                raise ValueError(f"unknown municipality of district {district.name}")
            if set(district.rates) != types:
                raise ValueError(
                    f"rates of district {district.name} do not match property_types"
                )
        names = {item.name for item in self.districts}
        for fall in self.trend.falls:
            if fall.district not in names or fall.property_type not in types:
                raise ValueError(
                    "trend.falls names an unknown district or property type"
                )
        labels = {label for item in self.property_types for label in item.labels}
        if labels & set(self.unknown_labels):
            raise ValueError("unknown_labels holds a known label")
        return self

    def district(self, name: str) -> District:
        return next(item for item in self.districts if item.name == name)

    def property_type(self, name: str) -> PropertyType:
        return next(item for item in self.property_types if item.name == name)

    def benchmark_cells(self) -> list[tuple[str, str]]:
        return [
            (district.name, item.name)
            for district in self.districts
            for item in self.property_types
            if item.benchmark
        ]


def load[Model: Strict](model: type[Model], file: Path) -> Model:
    """Read one settings file; text is not taken for a number, nor the reverse."""
    try:
        data = yaml.safe_load(file.read_text(encoding="utf-8"))
        return model.model_validate_json(json.dumps(data, default=str), strict=True)
    except ValidationError as error:
        problems = "; ".join(
            f"{'.'.join(map(str, item['loc'])) or 'settings'}: {item['msg']}"
            for item in error.errors()
        )
        raise SettingsError(f"{file.name}: {problems}") from error
    except (OSError, yaml.YAMLError) as error:
        raise SettingsError(f"{file.name}: {error}") from error


def load_market(folder: Path) -> MarketSettings:
    return load(MarketSettings, folder / "market.yaml")
