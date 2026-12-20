from etfbase import criteria

CRIT = criteria.load()


def ok(isin, name, role, atype="ETF", dist=""):
    return criteria.check(dict(isin=isin, name=name, asset_type=atype, distribution_manual=dist), role, CRIT)


def test_structure():
    assert ok("US46140H1068", "Invesco DB Agriculture Fund", "Cyclique", "ETF US")
    assert ok("XS2940466316", "iShares Bitcoin ETP", "Crypto", "ETP crypto")
    assert ok("GB00B15KXQ89", "WisdomTree Copper", "Cyclique", "ETC")          # contrats à terme
    assert not ok("IE00B4ND3602", "iShares Physical Gold ETC", "Or", "ETC")    # physique : entre


def test_replication_and_distribution():
    assert ok("IE00B4WXJJ64", "iShares Core € Govt Bond Swap", "Obligations d'État")
    assert not ok("IE0002XZSHO1", "iShares MSCI World Swap PEA UCITS ETF", "Actions")   # swap OK en actions
    assert ok("IE000CNSFAR2", "Amundi Core MSCI World UCITS ETF Dist", "Actions")
    assert ok("IE00B4WXJJ64", "iShares Core € Govt Bond UCITS ETF", "Obligations d'État", dist="distribuant")
    assert not ok("IE000BI8OT95", "Amundi Core MSCI World UCITS ETF Acc", "Actions")


def test_hedging_label():
    assert criteria.hedging("iShares Physical Gold EUR Hedged ETC") == "Couvert EUR"
    assert criteria.hedging("Xtrackers II US Treasuries UCITS ETF (EUR Hedged)") == "Couvert EUR"
    assert criteria.hedging("Vanguard FTSE All-World") == "Non couvert"
