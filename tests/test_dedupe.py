from etfbase.dedupe import fund_key, dedupe, is_accumulating


def same(a, b):
    return fund_key(a) == fund_key(b)


def test_share_classes_are_the_same_fund():
    assert same("Amundi Core MSCI World UCITS ETF Acc", "Amundi Core MSCI World UCITS ETF Dist")
    assert same("Xtrackers MSCI USA Swap II UCITS ETF 1D", "Xtrackers MSCI USA Swap II UCITS ETF 1C")
    assert same("iShares $ Treasury Bond 0-1yr UCITS ETF", "iShares $ Treasury Bond 0-1yr UCITS ETF USD (Dist)")
    assert same("BNP PARIBAS Easy ICAV - BNP Paribas Easy S&P 500 Scored", "BNP Paribas Easy S&P 500 Scored UCITS ETF")
    assert same("iShares India INR Govt Bond UCITS ETF", "iShares India INR Govt Bond UCITS ETF USD (Acc)")


def test_different_products_stay_separate():
    assert not same("iShares € High Yield Corp Bond UCITS ETF", "iShares $ High Yield Corp Bond UCITS ETF")
    assert not same("iShares MSCI China A UCITS ETF", "iShares MSCI China UCITS ETF USD Acc")
    assert not same("Xtrackers EUR Corporate Bond UCITS ETF", "Xtrackers USD Corporate Bond UCITS ETF 1D")
    assert not same("Xtrackers II US Treasuries UCITS ETF (EUR Hedged)", "Xtrackers II US Treasuries UCITS ETF 1D")
    assert not same("iShares Physical Gold ETC", "iShares Physical Gold EUR Hedged ETC")


def test_keeps_base_then_accumulating_then_cheapest():
    rows = [
        dict(isin="D", name="Amundi Core MSCI World UCITS ETF Dist", category="Actions Monde", ter="0.12", source="auto"),
        dict(isin="A", name="Amundi Core MSCI World UCITS ETF Acc", category="Actions Monde", ter="0.12", source="auto"),
    ]
    kept, others = dedupe(rows)
    assert [k["isin"] for k in kept] == ["A"] and others["A"][0]["isin"] == "D"
    rows.append(dict(isin="B", name="Amundi Core MSCI World UCITS ETF", category="Actions Monde", ter="0.2", source="base"))
    kept, _ = dedupe(rows)
    assert [k["isin"] for k in kept] == ["B"]          # ta base prime toujours
    assert is_accumulating("X UCITS ETF 1D") is False and is_accumulating("X 1C") is True


def test_same_share_written_two_ways_is_one_fund():
    from etfbase.dedupe import fund_key as k
    assert k("Amundi PEA S&P 500 Screened UCITS ETF - Acc") == k("Amundi PEA SP 500 Scrn UCITS ETF S-Acc")
    assert k("Amundi CAC 40 UCITS ETF S Acc") == k("Amundi CAC 40 UCITS ETF Acc")
    assert k("iShares MSCI China A UCITS ETF") != k("iShares MSCI China UCITS ETF")
