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
    with pytest.raises(RuntimeError, match="FIRDS couvre déjà Paris"):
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


FIRDS_XML = b"""<?xml version="1.0"?>
<BizData xmlns="urn:iso:std:iso:20022:tech:xsd:head.003.001.01"><Pyld><Document xmlns="urn:iso:std:iso:20022:tech:xsd:auth.017.001.02">
<FinInstrmRptgRefDataRpt><RefData><FinInstrmGnlAttrbts><Id>FR001400U5Q4</Id><FullNm>AMUNDI PEA MSCI WORLD UCITS ETF</FullNm>
<ClssfctnTp>CEOGEU</ClssfctnTp><NtnlCcy>EUR</NtnlCcy></FinInstrmGnlAttrbts><Issr>969500</Issr>
<TradgVnRltdAttrbts><Id>XPAR</Id><FrstTradDt>2024-01-01</FrstTradDt></TradgVnRltdAttrbts></RefData>
<RefData><FinInstrmGnlAttrbts><Id>FR001400U5Q4</Id><FullNm>AMUNDI PEA MSCI WORLD UCITS ETF</FullNm>
<ClssfctnTp>CEOGEU</ClssfctnTp><NtnlCcy>EUR</NtnlCcy></FinInstrmGnlAttrbts>
<TradgVnRltdAttrbts><Id>XETR</Id></TradgVnRltdAttrbts></RefData>
<RefData><FinInstrmGnlAttrbts><Id>LU0000000001</Id><FullNm>SOME OPEN-END FUND</FullNm><ClssfctnTp>CIOGEU</ClssfctnTp></FinInstrmGnlAttrbts>
<TradgVnRltdAttrbts><Id>XLUX</Id></TradgVnRltdAttrbts></RefData>
<RefData><FinInstrmGnlAttrbts><Id>IE0000000002</Id><FullNm>CLOSED ETF</FullNm><ClssfctnTp>CEOGEU</ClssfctnTp></FinInstrmGnlAttrbts>
<TradgVnRltdAttrbts><Id>XAMS</Id><TermntnDt>2020-01-01T00:00:00Z</TermntnDt></TradgVnRltdAttrbts></RefData>
</FinInstrmRptgRefDataRpt></Document></Pyld></BizData>"""


def test_firds_keeps_active_etfs_and_merges_venues():
    import io
    from etfbase.sources import firds
    out = firds.parse_xml(io.BytesIO(FIRDS_XML))
    assert list(out) == ["FR001400U5Q4"]                       # fonds non-ETF et ETF radié exclus
    assert out["FR001400U5Q4"]["venues"] == {"XPAR", "XETR"}   # un seul ISIN, deux places
    assert firds.venue_labels({"XPAR", "XETR", "ZZZZ"}) == "Paris, Xetra, +1 autre(s)"


def test_six_keeps_only_etfs():
    from etfbase.sources import six
    text = ("ShortName;ISIN;TradingBaseCurrency;ProductLine;ValorSymbol;IssuerNameFull\n"
            "$ High Yld Corp Bnd Enhncd Act;IE000T9NSP89;USD;ET;UHEB;iShares III plc\n"
            "2Xideas Gl MidC Lib CHF SC;LU2001262208;CHF;PF;2XMC;Global Funds Management S.A.\n")
    out = six.parse(text)
    assert list(out) == ["IE000T9NSP89"]
    assert out["IE000T9NSP89"]["mnemonic"] == "UHEB" and out["IE000T9NSP89"]["venues"] == {"XSWX"}
