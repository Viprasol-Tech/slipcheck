"""Read fills from CSV.

Part of slipcheck by Viprasol Tech Private Limited (https://viprasol.com).
"""

from __future__ import annotations

import csv
from collections.abc import Iterable
from pathlib import Path

from slipcheck.core import Fill

REQUIRED = ("symbol", "side", "qty", "price", "arrival_price")
OPTIONAL = ("order_id", "decision_price", "vwap", "fee")


def _number(raw: str, column: str, line: int) -> float:
    try:
        return float(raw)
    except ValueError:
        raise ValueError(f"line {line}: {column} is not a number: {raw!r}") from None


def parse_fills(rows: Iterable[str]) -> list[Fill]:
    """Parse CSV text lines (header first) into fills.

    Column names are case-insensitive. Without an ``order_id`` column every row is
    treated as its own order. Empty optional cells mean "not provided".
    """
    reader = csv.DictReader(rows)
    if reader.fieldnames is None:
        raise ValueError("the CSV is empty")
    columns = {name.strip().lower(): name for name in reader.fieldnames}
    missing = [c for c in REQUIRED if c not in columns]
    if missing:
        raise ValueError(f"missing required column(s): {', '.join(missing)}")

    fills: list[Fill] = []
    for row in reader:
        line = reader.line_num

        def cell(name: str, row: dict[str, str] = row) -> str:
            source = columns.get(name)
            return (row.get(source) or "").strip() if source else ""

        def optional(name: str, line: int = line) -> float | None:
            raw = cell(name)
            return _number(raw, name, line) if raw else None

        if not any(cell(c) for c in REQUIRED):
            continue  # blank line
        for name in REQUIRED:
            if not cell(name):
                raise ValueError(f"line {line}: {name} is empty")

        fills.append(
            Fill(
                order_id=cell("order_id") or f"row{line}",
                symbol=cell("symbol"),
                side=cell("side"),
                qty=_number(cell("qty"), "qty", line),
                price=_number(cell("price"), "price", line),
                arrival_price=_number(cell("arrival_price"), "arrival_price", line),
                decision_price=optional("decision_price"),
                vwap=optional("vwap"),
                fee=optional("fee") or 0.0,
            )
        )
    if not fills:
        raise ValueError("the CSV has no fills")
    return fills


def read_fills(path: str | Path) -> list[Fill]:
    """Read fills from a CSV file. See :func:`parse_fills` for the format."""
    with open(path, newline="", encoding="utf-8-sig") as fh:
        return parse_fills(fh)
