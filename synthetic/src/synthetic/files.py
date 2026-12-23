"""SYN-007: the JSON and CSV forms of a bulletin."""

import csv
import io
import json
from collections.abc import Sequence

from synthetic.bulletins import TABLE_1, TABLE_2, Bulletin, Row

TITLE_1 = "Weekly Real Estates Sales Bulletin"
TITLE_2 = "Weekly Residential Units Sales Bulletin"
NOTICE = "Synthetic demo data - not a real bulletin"


def json_bytes(data: object) -> bytes:
    """One form of JSON for every file, so the same data gives the same bytes."""
    return (json.dumps(data, ensure_ascii=False, indent=1) + "\n").encode("utf-8")


def to_json(bulletin: Bulletin) -> bytes:
    return json_bytes(
        {
            "bulletin_id": bulletin.name,
            "notice": NOTICE,
            "period_start": bulletin.week.start.isoformat(),
            "period_end": bulletin.week.end.isoformat(),
            "real_estate_sales": _table(
                TITLE_1, TABLE_1, bulletin.table_1, bulletin.total_1
            ),
            "residential_units_sales": _table(
                TITLE_2, TABLE_2, bulletin.table_2, bulletin.total_2
            ),
        }
    )


def _table(
    title: str, columns: Sequence[str], rows: list[Row], total: Row
) -> dict[str, object]:
    return {
        "title": title,
        "columns": list(columns),
        "rows": [dict(zip(columns, row, strict=True)) for row in rows],
        "total": {
            name: text for name, text in zip(columns, total, strict=True) if text
        },
    }


def to_csv(bulletin: Bulletin) -> bytes:
    """Both tables, one after the other, each with its header row and total line."""
    text = io.StringIO()
    writer = csv.writer(text, lineterminator="\n")
    writer.writerow(TABLE_1)
    writer.writerows([*bulletin.table_1, bulletin.total_1])
    writer.writerow(TABLE_2)
    writer.writerows([*bulletin.table_2, bulletin.total_2])
    return text.getvalue().encode("utf-8")
