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


def test_replication_label():
    assert criteria.replication(dict(name="Amundi PEA S&P 500", pea="true", category="Actions USA")).startswith("Synthétique")
    assert criteria.replication(dict(name="Amundi PEA MSCI Europe", pea="true", category="Actions Europe")) == "Physique (présumé)"
    assert criteria.replication(dict(name="iShares Physical Gold ETC", asset_type="ETC", category="Or")) == "Physique"


def test_crypto_and_etn_never_enter():
    assert ok("GB00BLD4ZL17", "Xtrackers Galaxy Physical Bitcoin ETC", "Satellite", "ETC") == ["crypto exclue"]
    assert ok("DE000A3GXNV0", "VanEck Bitcoin ETN A", "Satellite") == ["crypto exclue"]
    assert ok("XS0000000000", "Some Commodity ETN", "Cyclique") == ["ETN : ni ETF ni ETC"]


def test_futures_etc_excluded_and_manual_replication():
    assert ok("DE000ETC0811", "SG ETC Gas Oil Future", "Cyclique") == ["ETC non adossé à du physique (contrats à terme ou swap)"]
    assert criteria.replication(dict(name="Invesco Energy S&P US Select Sector", replication_manual="synthétique")).startswith("Synthétique")
