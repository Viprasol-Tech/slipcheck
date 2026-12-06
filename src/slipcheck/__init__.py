"""slipcheck: transaction cost analysis for trading fills.

Part of slipcheck by Viprasol Tech Private Limited (https://viprasol.com).
"""

from slipcheck.core import Fill, OrderCost, Summary, analyze, order_cost, summarize, summarize_by
from slipcheck.loader import parse_fills, read_fills

__version__ = "0.1.0"

__all__ = [
    "Fill",
    "OrderCost",
    "Summary",
    "__version__",
    "analyze",
    "order_cost",
    "parse_fills",
    "read_fills",
    "summarize",
    "summarize_by",
]
