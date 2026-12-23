"""Bulletin weeks and calendar quarters (SYN-003, SYN-005)."""

import calendar
from dataclasses import dataclass
from datetime import date, timedelta

_SUNDAY = 6
_WORKING_DAYS = 5


@dataclass(frozen=True, order=True)
class Quarter:
    year: int
    number: int

    @classmethod
    def of(cls, day: date) -> "Quarter":
        return cls(day.year, (day.month - 1) // 3 + 1)

    @classmethod
    def parse(cls, text: str) -> "Quarter":
        year, number = text.split("Q")
        return cls(int(year), int(number))

    def plus(self, quarters: int) -> "Quarter":
        index = self.year * 4 + self.number - 1 + quarters
        return Quarter(index // 4, index % 4 + 1)

    @property
    def first_day(self) -> date:
        return date(self.year, 3 * self.number - 2, 1)

    @property
    def last_day(self) -> date:
        return self.plus(1).first_day - timedelta(days=1)

    def __str__(self) -> str:
        return f"{self.year}Q{self.number}"


@dataclass(frozen=True, order=True)
class Week:
    start: date

    @property
    def end(self) -> date:
        return self.start + timedelta(days=_WORKING_DAYS - 1)

    @property
    def quarter(self) -> Quarter:
        return Quarter.of(self.end)

    def sale_days(self) -> list[date]:
        """The week's days that lie in the quarter the week ends in.

        So a sale is in the same quarter by registration date and by week end (SYN-003).
        """
        days = [self.start + timedelta(days=offset) for offset in range(_WORKING_DAYS)]
        return [day for day in days if Quarter.of(day) == self.quarter]


def whole_weeks(first: date, last: date) -> list[Week]:
    """Every Sunday-Thursday week that lies wholly between two dates."""
    day = first + timedelta(days=(_SUNDAY - first.weekday()) % 7)
    weeks = []
    while Week(day).end <= last:
        weeks.append(Week(day))
        day += timedelta(days=7)
    return weeks


def full_quarters(first: date, last: date) -> list[Quarter]:
    """The calendar quarters wholly between two dates (D-33)."""
    quarter = Quarter.of(first)
    found = []
    while quarter.first_day <= last:
        if quarter.first_day >= first and quarter.last_day <= last:
            found.append(quarter)
        quarter = quarter.plus(1)
    return found


def add_months(day: date, months: int) -> date:
    index = day.year * 12 + day.month - 1 + months
    year, month = index // 12, index % 12 + 1
    return date(year, month, min(day.day, calendar.monthrange(year, month)[1]))
