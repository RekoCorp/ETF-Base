from etfbase import fx


def test_conversion_uses_fund_currency():
    assert round(fx.aum_eur(165e9, "iShares Nikkei 225 ETF JPY A", "")) == round(165e9 / fx.rates()["JPY"])
    assert fx.aum_eur(1e9, "Amundi PEA S&P 500", "EUR") == 1e9
    assert fx.aum_eur(None, "x") is None
    assert fx.fund_currency("iShares Core S&P 500 UCITS ETF USD (Acc)") == "USD"


def test_us_twin_listing_is_never_used_for_a_ucits_etf():
    from etfbase.sources.market import european
    assert european(["SMH", "SMH.L", "VVSM.DE", "COPX"]) == ["SMH.L", "VVSM.DE"]
