import pandas as pd
from etfbase.sources import xetra, market
from etfbase.discover import match_category

SAMPLE = """Market:;XETR
Date Last Update:;19.12.2026
Product Status;Instrument Status;Instrument;ISIN;WKN;Mnemonic;Instrument Type
Active;Active;ISHSIII-CORE MSCI WLD DLA;IE00B4L5Y983;A0RPWH;EUNL;ETF
Active;Active;1+1 AG INH O.N.;DE0005545503;554550;1U1;CS
"""


def test_xetra_parse_keeps_only_funds():
    out = xetra.parse(SAMPLE)
    assert list(out) == ["IE00B4L5Y983"] and out["IE00B4L5Y983"]["mnemonic"] == "EUNL"


def test_category_match():
    assert match_category("ISHSIII-CORE MSCI WLD DLA", {"Actions Monde": ["MSCI WLD"]}) == "Actions Monde"


def test_metrics_math():
    closes = pd.Series([100.0 * (1.001 ** i) for i in range(800)])
    m = market._metrics_from_closes(closes, pd.Series([1000] * 800))
    assert abs(m["perf_1y"] - (1.001 ** 252 - 1) * 100) < 0.01
    assert m["max_drawdown_5y"] == 0
    assert m["avg_volume_3m"] == 1000


def test_correlation_identical_series_is_one():
    idx = pd.date_range("2025-01-01", periods=400, freq="B")
    import numpy as np
    c = pd.Series(100 * np.cumprod(1 + np.random.default_rng(0).normal(0, 0.01, 400)), index=idx)
    assert market.correlation(c, c) == 1.0
    assert market.correlation(c, None) == ""
