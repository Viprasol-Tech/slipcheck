<div align="center">

<img src="docs/assets/logo.png" alt="Viprasol Tech logo" width="120" />

# slipcheck

**Your backtest assumed you'd fill at the close. How much is execution really costing you?**

_Built and maintained by [Viprasol Tech](https://viprasol.com) — Fintech Experts. Full-Stack Builders._

[![CI](https://img.shields.io/github/actions/workflow/status/Viprasol-Tech/slipcheck/ci.yml?branch=main&style=flat-square&label=CI)](https://github.com/Viprasol-Tech/slipcheck/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-black?style=flat-square)](LICENSE)
[![Python](https://img.shields.io/badge/python-3.11%2B-blue?style=flat-square)](https://www.python.org/)
[![Dependencies](https://img.shields.io/badge/dependencies-0-brightgreen?style=flat-square)](pyproject.toml)
[![Code style: ruff](https://img.shields.io/badge/code%20style-ruff-261230?style=flat-square)](https://github.com/astral-sh/ruff)
[![Telegram](https://img.shields.io/badge/Telegram-help-26A5E4?style=flat-square)](https://t.me/viprasol_help)

</div>

---

Every live strategy leaks money between the moment it decides to trade and the moment the last share fills. `slipcheck` is a small transaction cost analysis (TCA) tool: give it a CSV of your fills and it tells you, per order and in aggregate, how many basis points you lost to **delay**, **market impact** and **fees**, and how you did against the **interval VWAP**.

It is a typed Python library and a `slipcheck` CLI with **zero dependencies**.

> ## ⚠️ Disclaimer
> This software is for **educational and research purposes only** and is **not financial advice**. The numbers are only as good as the arrival, decision and VWAP prices you feed in. Use at your own risk. Viprasol Tech is not affiliated with any broker or exchange.

## ✨ Features

- 🧮 **Implementation shortfall** per order, split into parts that add up exactly: `shortfall = delay + impact + fees`.
- ⏱️ **Delay cost:** how far the price moved between your signal (decision price) and the order reaching the market (arrival price).
- 💥 **Market impact:** your average fill price against the arrival mid.
- 📊 **VWAP slippage:** your fills against the market VWAP over the order's life.
- 🧾 **Fees and rebates** folded into the same basis-point scale.
- ⚖️ **Notional-weighted** totals, so one tiny bad fill doesn't distort the picture.
- 🗂️ **Group by symbol or side**, or just the total (`--by none`).
- 🔎 **Worst orders first** with `--top N`.
- 🚦 **`--fail-above BPS`** exits non-zero when costs drift, for CI or a cron alert.
- 🧩 **Multi-fill orders:** partial fills are volume-weighted into one parent order; inconsistent rows are rejected with the line number.
- 📄 **`--json`** output for dashboards and notebooks.

## 🚀 Quickstart

```bash
git clone https://github.com/Viprasol-Tech/slipcheck.git
cd slipcheck
python -m pip install .
slipcheck examples/fills.csv
```

```text
slipcheck: execution cost in bps of paper notional (positive = cost)

group        orders       notional    delay   impact     fees  shortfall  vs VWAP         cost
----------------------------------------------------------------------------------------------
AAPL              2     171,595.00    +2.62    +6.76    +0.26      +9.64    +3.26       165.50
MSFT              2     228,740.00    +4.81    +4.48    +0.12      +9.41    +2.62       215.25
NVDA              2     205,960.00   +12.62   +16.02    +0.39     +29.03    +3.40       598.00
ALL               6     606,295.00    +6.84    +9.05    +0.25     +16.14    +3.07       978.75

Worst 5 order(s) by shortfall:
  N1           NVDA       buy  qty=1000 avg=128.4 shortfall=+39.48 bps (505.00)
  M1           MSFT       buy  qty=300 avg=415.425 shortfall=+15.19 bps (189.00)
  N2           NVDA       sell qty=600 avg=129.95 shortfall=+11.91 bps (93.00)
  A1           AAPL       buy  qty=500 avg=190.152 shortfall=+10.90 bps (103.50)
  A2           AAPL       sell qty=400 avg=191.4 shortfall=+8.09 bps (62.00)
```

More options:

```bash
slipcheck examples/fills.csv --by side --top 3
slipcheck examples/fills.csv --json --top 1
slipcheck examples/fills.csv --by none --fail-above 20   # exit 1 if costs exceed 20 bps
```

## 📥 Input format

One row per fill. Column names are case-insensitive; extra columns are ignored.

| Column | Required | Meaning |
|---|---|---|
| `symbol` | ✅ | Instrument |
| `side` | ✅ | `buy`/`sell` (or `b`/`s`) |
| `qty` | ✅ | Filled quantity (positive) |
| `price` | ✅ | Fill price |
| `arrival_price` | ✅ | Mid price when the order reached the market |
| `order_id` | | Groups fills into one parent order. Without it, each row is its own order |
| `decision_price` | | Price when the strategy decided to trade. Enables delay cost |
| `vwap` | | Market VWAP over the order's lifetime. Enables VWAP slippage |
| `fee` | | Commission and fees in currency for this fill (negative for a rebate) |

All fills of one order must agree on symbol, side, arrival, decision and VWAP prices.

## 📐 How it's calculated

For an order with side sign `s` (+1 buy, −1 sell), filled quantity `Q`, volume-weighted fill price `P̄`, arrival `A` and decision `D` (falls back to `A`):

| Component | Currency |
|---|---|
| Delay | `s · (A − D) · Q` |
| Impact | `s · (P̄ − A) · Q` |
| Fees | `Σ fee` |
| **Shortfall** | `s · (P̄ − D) · Q + Σ fee` |
| VWAP slippage | `s · (P̄ − VWAP) · Q` |

Each is converted to basis points of the **paper notional** `Q · D`. One shared denominator is what makes the components add up exactly. Group and total figures are summed currency divided by summed paper notional (notional-weighted). Positive means cost; negative means you beat the benchmark.

## 🐍 Library use

```python
from slipcheck import Fill, analyze, summarize

orders = analyze(
    [
        Fill("o1", "BTCUSDT", "buy", qty=0.5, price=64_120.0, arrival_price=64_100.0, fee=12.8),
    ]
)
print(round(orders[0].shortfall_bps, 2), round(summarize(orders).impact_bps, 2))
```

## 🗺️ Roadmap

- [ ] Opportunity cost for unfilled quantity (needs `order_qty`)
- [ ] Post-trade markouts (price N seconds after each fill)
- [ ] Time-of-day and venue breakdowns
- [ ] HTML report

## 🤝 Contributing

Issues and PRs are welcome. See [CONTRIBUTING.md](CONTRIBUTING.md).

## 📬 Contact — Viprasol Tech Private Limited

- 🌐 Website: [viprasol.com](https://viprasol.com)
- ✉️ Email: [support@viprasol.com](mailto:support@viprasol.com)
- 💬 Telegram: [t.me/viprasol_help](https://t.me/viprasol_help) · 📱 WhatsApp: +91 96336 52112
- 🐙 GitHub: [@Viprasol-Tech](https://github.com/Viprasol-Tech) · 💼 [LinkedIn](https://www.linkedin.com/in/viprasol/) · 𝕏 [@viprasol](https://twitter.com/viprasol)

> *Viprasol Tech — fintech software, algorithmic trading systems, MT4/MT5 bots,
> AI voice agents, and B2B SaaS. Need a custom build? [Get in touch](mailto:support@viprasol.com).*

## 📄 License

[MIT](LICENSE) © 2025 Viprasol Tech Private Limited
