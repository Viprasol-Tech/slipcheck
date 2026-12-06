"""``slipcheck`` command-line interface.

Part of slipcheck by Viprasol Tech Private Limited (https://viprasol.com).
"""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Callable, Sequence
from dataclasses import asdict

from slipcheck import __version__
from slipcheck.core import OrderCost, Summary, analyze, summarize, summarize_by, worst
from slipcheck.loader import read_fills

GROUPINGS: dict[str, Callable[[OrderCost], str]] = {
    "symbol": lambda o: o.symbol,
    "side": lambda o: o.side,
}


def _fmt(value: float | None) -> str:
    return "-" if value is None else f"{value:+.2f}"


def _summary_table(rows: Sequence[Summary], label: str) -> list[str]:
    head = (
        f"{label:<12} {'orders':>6} {'notional':>14} {'delay':>8} {'impact':>8} "
        f"{'fees':>8} {'shortfall':>10} {'vs VWAP':>8} {'cost':>12}"
    )
    out = [head, "-" * len(head)]
    for s in rows:
        out.append(
            f"{s.group:<12} {s.orders:>6} {s.paper_notional:>14,.2f} {_fmt(s.delay_bps):>8} "
            f"{_fmt(s.impact_bps):>8} {_fmt(s.fees_bps):>8} {_fmt(s.shortfall_bps):>10} "
            f"{_fmt(s.vwap_bps):>8} {s.shortfall:>12,.2f}"
        )
    return out


def render_text(total: Summary, groups: Sequence[Summary], top: Sequence[OrderCost]) -> str:
    lines = ["slipcheck: execution cost in bps of paper notional (positive = cost)", ""]
    lines += [*_summary_table([*groups, total], "group"), ""]
    if top:
        lines.append(f"Worst {len(top)} order(s) by shortfall:")
        for o in top:
            lines.append(
                f"  {o.order_id:<12} {o.symbol:<10} {o.side:<4} qty={o.qty:g} "
                f"avg={o.avg_price:g} shortfall={o.shortfall_bps:+.2f} bps ({o.shortfall:,.2f})"
            )
    return "\n".join(lines)


def render_json(total: Summary, groups: Sequence[Summary], top: Sequence[OrderCost]) -> str:
    payload = {
        "total": asdict(total),
        "groups": [asdict(g) for g in groups],
        "worst": [{**asdict(o), "shortfall_bps": o.shortfall_bps} for o in top],
    }
    return json.dumps(payload, indent=2)


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="slipcheck",
        description="Transaction cost analysis: slippage, implementation shortfall and fees.",
    )
    p.add_argument("csv", help="fills CSV (symbol, side, qty, price, arrival_price, ...)")
    p.add_argument("--by", choices=[*GROUPINGS, "none"], default="symbol", help="group rows")
    p.add_argument("--top", type=int, default=5, help="list the N worst orders (default 5)")
    p.add_argument("--json", action="store_true", help="print JSON instead of a table")
    p.add_argument(
        "--fail-above",
        type=float,
        metavar="BPS",
        help="exit with status 1 if total shortfall exceeds BPS (for CI / monitoring)",
    )
    p.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    return p


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        orders = analyze(read_fills(args.csv))
    except (OSError, ValueError) as exc:
        print(f"slipcheck: error: {exc}", file=sys.stderr)
        return 2

    total = summarize(orders)
    groups = [] if args.by == "none" else summarize_by(orders, GROUPINGS[args.by])
    top = worst(orders, args.top)
    print(render_json(total, groups, top) if args.json else render_text(total, groups, top))

    if args.fail_above is not None and total.shortfall_bps > args.fail_above:
        print(
            f"slipcheck: shortfall {total.shortfall_bps:.2f} bps exceeds {args.fail_above} bps",
            file=sys.stderr,
        )
        return 1
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
