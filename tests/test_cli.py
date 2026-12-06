import json
from pathlib import Path

import pytest

from slipcheck import parse_fills
from slipcheck.cli import main

EXAMPLE = Path(__file__).parent.parent / "examples" / "fills.csv"


def test_example_text_report(capsys: pytest.CaptureFixture[str]) -> None:
    assert main([str(EXAMPLE)]) == 0
    out = capsys.readouterr().out
    assert "NVDA" in out and "ALL" in out
    assert "N1" in out  # worst order


def test_example_json_matches_hand_calculation(capsys: pytest.CaptureFixture[str]) -> None:
    assert main([str(EXAMPLE), "--json", "--top", "1"]) == 0
    data = json.loads(capsys.readouterr().out)
    n1 = data["worst"][0]
    assert n1["order_id"] == "N1"
    # buy 1000 @ 128.40, decided at 127.90, fee 5 -> 505 on 127,900 notional
    assert n1["shortfall_bps"] == pytest.approx(505 / 127_900 * 10_000)
    assert data["total"]["orders"] == 6
    assert len(data["groups"]) == 3


def test_fail_above_gate(capsys: pytest.CaptureFixture[str]) -> None:
    assert main([str(EXAMPLE), "--by", "none", "--fail-above", "5"]) == 1
    assert "exceeds" in capsys.readouterr().err
    assert main([str(EXAMPLE), "--fail-above", "100"]) == 0


def test_bad_file_reports_error(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    bad = tmp_path / "bad.csv"
    bad.write_text("symbol,side,qty,price\nX,buy,1,2\n")
    assert main([str(bad)]) == 2
    assert "arrival_price" in capsys.readouterr().err
    assert main([str(tmp_path / "missing.csv")]) == 2


def test_parse_fills_details() -> None:
    fills = parse_fills(
        [
            "Symbol,Side,Qty,Price,Arrival_Price,Fee\n",
            "X,buy,1,2,2,\n",
            ",,,,,\n",
            "Y,sell,3,4,4,0.5\n",
        ]
    )
    assert [f.order_id for f in fills] == ["row2", "row4"]
    assert fills[0].fee == 0.0 and fills[1].fee == 0.5
    assert fills[0].decision_price is None


@pytest.mark.parametrize(
    ("text", "message"),
    [
        ("", "empty"),
        ("symbol,side,qty,price,arrival_price\n", "no fills"),
        ("symbol,side,qty,price,arrival_price\nX,buy,one,2,2\n", "line 2: qty"),
        ("symbol,side,qty,price,arrival_price\nX,,1,2,2\n", "side is empty"),
    ],
)
def test_parse_fills_errors(text: str, message: str) -> None:
    with pytest.raises(ValueError, match=message):
        parse_fills(text.splitlines(keepends=True))
