"""Transaction cost analysis: turn fills into per-order and aggregate execution costs.

Part of slipcheck by Viprasol Tech Private Limited (https://viprasol.com).

Every cost is computed in currency first and then expressed in basis points of the
order's *paper notional*: filled quantity times the decision price (or the arrival
price when no decision price is given). Because all components share that one
denominator they add up exactly::

    shortfall = delay + impact + fees

A positive number is a cost; a negative number means the execution beat the benchmark.
"""

from __future__ import annotations

import math
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass
from typing import TypeVar

BPS = 10_000.0

T = TypeVar("T")

_SIDES = {"buy": 1, "b": 1, "sell": -1, "s": -1}


@dataclass(frozen=True)
class Fill:
    """One execution (a fill) belonging to a parent order.

    ``arrival_price`` is the mid price when the order reached the market.
    ``decision_price`` is the price when the strategy decided to trade (optional).
    ``vwap`` is the market VWAP over the order's lifetime (optional).
    ``fee`` is commission plus exchange fees in currency; negative for a rebate.
    """

    order_id: str
    symbol: str
    side: str
    qty: float
    price: float
    arrival_price: float
    decision_price: float | None = None
    vwap: float | None = None
    fee: float = 0.0


@dataclass(frozen=True)
class OrderCost:
    """Execution cost of one parent order. Currency fields are positive for a cost."""

    order_id: str
    symbol: str
    side: str
    qty: float
    avg_price: float
    paper_notional: float
    delay: float
    impact: float
    fees: float
    vwap_slippage: float | None

    @property
    def shortfall(self) -> float:
        """Implementation shortfall in currency: delay + impact + fees."""
        return self.delay + self.impact + self.fees

    def bps(self, amount: float) -> float:
        """Express a currency amount in basis points of this order's paper notional."""
        return amount / self.paper_notional * BPS

    @property
    def shortfall_bps(self) -> float:
        return self.bps(self.shortfall)


@dataclass(frozen=True)
class Summary:
    """Notional-weighted costs for a group of orders, in basis points."""

    group: str
    orders: int
    paper_notional: float
    delay_bps: float
    impact_bps: float
    fees_bps: float
    shortfall_bps: float
    shortfall: float
    vwap_bps: float | None


def side_sign(side: str) -> int:
    """Return +1 for a buy and -1 for a sell. Raises ``ValueError`` otherwise."""
    try:
        return _SIDES[side.strip().lower()]
    except KeyError:
        raise ValueError(f"side must be buy or sell, got {side!r}") from None


def _check_positive(name: str, value: float, order_id: str) -> None:
    if not math.isfinite(value) or value <= 0:
        raise ValueError(f"order {order_id}: {name} must be a positive number, got {value}")


def _same(order_id: str, name: str, values: Iterable[T]) -> T:
    distinct = set(values)
    if len(distinct) > 1:
        shown = sorted(str(v) for v in distinct)
        raise ValueError(f"order {order_id}: fills disagree on {name}: {shown}")
    return distinct.pop()


def order_cost(fills: Sequence[Fill]) -> OrderCost:
    """Aggregate the fills of a single parent order into an :class:`OrderCost`."""
    if not fills:
        raise ValueError("an order needs at least one fill")
    oid = fills[0].order_id
    if {f.order_id for f in fills} != {oid}:
        raise ValueError("all fills passed to order_cost must share one order_id")

    symbol = _same(oid, "symbol", (f.symbol for f in fills))
    sign = _same(oid, "side", (side_sign(f.side) for f in fills))
    arrival = _same(oid, "arrival_price", (f.arrival_price for f in fills))
    decision = _same(oid, "decision_price", (f.decision_price for f in fills))
    vwap = _same(oid, "vwap", (f.vwap for f in fills))

    _check_positive("arrival_price", arrival, oid)
    if decision is not None:
        _check_positive("decision_price", decision, oid)
    if vwap is not None:
        _check_positive("vwap", vwap, oid)
    for f in fills:
        _check_positive("qty", f.qty, oid)
        _check_positive("price", f.price, oid)
        if not math.isfinite(f.fee):
            raise ValueError(f"order {oid}: fee must be a finite number, got {f.fee}")

    qty = sum(f.qty for f in fills)
    avg = sum(f.qty * f.price for f in fills) / qty
    fees = sum(f.fee for f in fills)
    reference = arrival if decision is None else decision

    return OrderCost(
        order_id=oid,
        symbol=symbol,
        side="buy" if sign > 0 else "sell",
        qty=qty,
        avg_price=avg,
        paper_notional=qty * reference,
        delay=0.0 if decision is None else sign * (arrival - decision) * qty,
        impact=sign * (avg - arrival) * qty,
        fees=fees,
        vwap_slippage=None if vwap is None else sign * (avg - vwap) * qty,
    )


def analyze(fills: Iterable[Fill]) -> list[OrderCost]:
    """Group fills by ``order_id`` (keeping first-seen order) and cost each order."""
    groups: dict[str, list[Fill]] = {}
    for f in fills:
        groups.setdefault(f.order_id, []).append(f)
    return [order_cost(g) for g in groups.values()]


def summarize(orders: Sequence[OrderCost], group: str = "ALL") -> Summary:
    """Notional-weighted summary of ``orders``. Raises ``ValueError`` if empty."""
    if not orders:
        raise ValueError("no orders to summarize")
    notional = sum(o.paper_notional for o in orders)

    def bps(total: float, base: float) -> float:
        return total / base * BPS

    with_vwap = [o for o in orders if o.vwap_slippage is not None]
    vwap_bps = None
    if with_vwap:
        vwap_total = sum(o.vwap_slippage or 0.0 for o in with_vwap)
        vwap_bps = bps(vwap_total, sum(o.paper_notional for o in with_vwap))

    shortfall = sum(o.shortfall for o in orders)
    return Summary(
        group=group,
        orders=len(orders),
        paper_notional=notional,
        delay_bps=bps(sum(o.delay for o in orders), notional),
        impact_bps=bps(sum(o.impact for o in orders), notional),
        fees_bps=bps(sum(o.fees for o in orders), notional),
        shortfall_bps=bps(shortfall, notional),
        shortfall=shortfall,
        vwap_bps=vwap_bps,
    )


def summarize_by(orders: Sequence[OrderCost], key: Callable[[OrderCost], str]) -> list[Summary]:
    """One :class:`Summary` per distinct ``key(order)``, sorted by group name."""
    buckets: dict[str, list[OrderCost]] = {}
    for o in orders:
        buckets.setdefault(key(o), []).append(o)
    return [summarize(buckets[k], k) for k in sorted(buckets)]


def worst(orders: Sequence[OrderCost], n: int) -> list[OrderCost]:
    """The ``n`` orders with the highest shortfall in basis points."""
    return sorted(orders, key=lambda o: o.shortfall_bps, reverse=True)[: max(n, 0)]
