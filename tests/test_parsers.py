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


def test_correlation_handles_7_day_crypto_vs_5_day_etf():
    import numpy as np
    rng = np.random.default_rng(1)
    days7 = pd.date_range("2025-01-01", periods=560, freq="D")
    crypto = pd.Series(100 * np.cumprod(1 + rng.normal(0, 0.02, 560)), index=days7)
    etf = crypto[crypto.index.dayofweek < 5]          # même actif, coté en semaine seulement
    assert market.correlation(etf, crypto) > 0.95


def test_category_and_keywords():
    import yaml
    from etfbase import CONFIG
    cats = yaml.safe_load((CONFIG / "categories.yml").read_text(encoding="utf-8"))["categories"]
    assert match_category("iShares € Germany Govt Bond 0-1yr", cats) == "Cash EUR"
    assert match_category("I.EB.R.GO.GE.0-1Y UE EOD", cats) == "Cash EUR"
    assert match_category("iShares $ Treasury Bond 0-1yr", cats) == "Cash USD"
    assert match_category("Xtrackers II USD Overnight Rate Swap", cats) == "Cash USD"


def test_euronext_parse():
    from etfbase.sources import euronext
    text = ('"European ETFs"\n"20 Dec 2026"\n"Name";"ISIN";"Symbol";"Market";"Currency"\n'
            '"AMUNDI PEA MSCI WORLD";"FR001400U5Q4";"DCAM";"Euronext Paris";"EUR"\n'
            '"BAD";"XX";"B";"Euronext Paris";"EUR"\n')
    out = euronext.parse(text)
    assert list(out) == ["FR001400U5Q4"] and out["FR001400U5Q4"]["mnemonic"] == "DCAM"


def test_euronext_empty_export_is_a_clear_error():
    import pytest
    from etfbase.sources import euronext
    with pytest.raises(RuntimeError, match="session de navigateur"):
        euronext.parse('"European "\n"20 Dec 2026"\n"All datapoints provided as of end of last active trading day."\n')


def test_fossil_vs_renewable_and_sector_before_region():
    import yaml
    from etfbase import CONFIG
    cats = yaml.safe_load((CONFIG / "categories.yml").read_text(encoding="utf-8"))["categories"]
    reg = set(yaml.safe_load((CONFIG / "selection.yml").read_text(encoding="utf-8"))["regional"])
    fossil, green = "Énergie fossile (pétrole & gaz)", "Énergies renouvelables"
    assert match_category("Xtrackers MSCI USA Energy UCITS ETF 1D", cats, reg) == fossil
    assert match_category("ISHS-ST.E.600 OIL+GAS U.ETF", cats, reg) == fossil
    assert match_category("Invesco Wind Energy UCITS ETF", cats, reg) == green
    assert match_category("L&G Clean Energy UCITS ETF", cats, reg) == green
    assert match_category("iShares Core S&P 500", cats, reg) == "Actions USA"
