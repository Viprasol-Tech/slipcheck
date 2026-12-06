import math

import pytest

from slipcheck import Fill, analyze, order_cost, summarize, summarize_by
from slipcheck.core import side_sign, worst


def fill(**kw: object) -> Fill:
    base: dict[str, object] = {
        "order_id": "o1",
        "symbol": "XYZ",
        "side": "buy",
        "qty": 100.0,
        "price": 101.0,
        "arrival_price": 100.0,
    }
    base.update(kw)
    return Fill(**base)  # type: ignore[arg-type]


def test_buy_above_arrival_is_a_cost() -> None:
    o = order_cost([fill()])
    assert o.impact == pytest.approx(100.0)
    assert o.shortfall_bps == pytest.approx(100.0)  # 1% of 10,000 notional


def test_sell_below_arrival_is_a_cost() -> None:
    o = order_cost([fill(side="sell", price=99.0)])
    assert o.impact == pytest.approx(100.0)


def test_beating_arrival_is_negative() -> None:
    o = order_cost([fill(price=99.5)])
    assert o.shortfall_bps == pytest.approx(-50.0)


def test_components_add_up_to_shortfall() -> None:
    o = order_cost([fill(decision_price=99.0, fee=5.0)])
    assert o.delay == pytest.approx(100.0)
    assert o.impact == pytest.approx(100.0)
    assert o.fees == pytest.approx(5.0)
    # shortfall vs decision price: (101 - 99) * 100 + 5
    assert o.shortfall == pytest.approx(205.0)
    assert o.paper_notional == pytest.approx(9_900.0)
    assert o.bps(o.delay) + o.bps(o.impact) + o.bps(o.fees) == pytest.approx(o.shortfall_bps)


def test_multiple_fills_use_volume_weighted_average() -> None:
    o = order_cost([fill(qty=100, price=101.0, fee=1), fill(qty=300, price=102.0, fee=2)])
    assert o.qty == 400
    assert o.avg_price == pytest.approx(101.75)
    assert o.fees == pytest.approx(3.0)


def test_vwap_slippage() -> None:
    o = order_cost([fill(vwap=100.5)])
    assert o.vwap_slippage == pytest.approx(50.0)
    assert order_cost([fill()]).vwap_slippage is None


def test_inconsistent_arrival_price_is_rejected() -> None:
    with pytest.raises(ValueError, match="disagree on arrival_price"):
        order_cost([fill(), fill(arrival_price=100.5)])


def test_inconsistent_side_is_rejected() -> None:
    with pytest.raises(ValueError, match="disagree on side"):
        order_cost([fill(), fill(side="sell")])


@pytest.mark.parametrize("bad", [{"qty": 0}, {"price": -1}, {"arrival_price": math.nan}])
def test_bad_numbers_are_rejected(bad: dict[str, float]) -> None:
    with pytest.raises(ValueError, match="positive"):
        order_cost([fill(**bad)])


def test_side_aliases() -> None:
    assert side_sign(" BUY ") == 1
    assert side_sign("s") == -1
    with pytest.raises(ValueError):
        side_sign("short")


def test_summary_is_notional_weighted() -> None:
    small = fill(order_id="a", qty=10, price=110.0)  # 1000 bps on 1,000
    big = fill(order_id="b", qty=990, price=100.0)  # 0 bps on 99,000
    s = summarize(analyze([small, big]))
    assert s.orders == 2
    assert s.shortfall_bps == pytest.approx(10.0)
    assert s.vwap_bps is None


def test_summarize_by_symbol_and_worst() -> None:
    orders = analyze([fill(order_id="a", symbol="B"), fill(order_id="b", symbol="A", price=100.0)])
    groups = summarize_by(orders, lambda o: o.symbol)
    assert [g.group for g in groups] == ["A", "B"]
    assert [o.order_id for o in worst(orders, 1)] == ["a"]


def test_summarize_empty_raises() -> None:
    with pytest.raises(ValueError):
        summarize([])
