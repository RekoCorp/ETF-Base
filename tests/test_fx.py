from etfbase import fx


def test_conversion_uses_fund_currency():
    assert round(fx.aum_eur(165e9, "iShares Nikkei 225 ETF JPY A", "")) == round(165e9 / fx.rates()["JPY"])
    assert fx.aum_eur(1e9, "Amundi PEA S&P 500", "EUR") == 1e9
    assert fx.aum_eur(None, "x") is None
    assert fx.fund_currency("iShares Core S&P 500 UCITS ETF USD (Acc)") == "USD"
