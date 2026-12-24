from etfbase import criteria

CRIT = criteria.load()


def ok(isin, name, category, atype="ETF", dist="", cfi=""):
    # « Obligations d'État » : la brique ; on prend l'une de ses catégories (config/criteres.yml).
    category = {"Obligations d'État": "Obligations Europe"}.get(category, category)
    return criteria.check(dict(isin=isin, name=name, category=category, asset_type=atype,
                               distribution_manual=dist, cfi=cfi), CRIT)


def test_structure():
    assert ok("US46140H1068", "Invesco DB Agriculture Fund", "Cyclique", "ETF US")
    assert ok("XS2940466316", "iShares Bitcoin ETP", "Crypto", "ETP crypto")
    assert ok("GB00B15KXQ89", "WisdomTree Copper", "Cyclique", "ETC")          # contrats à terme
    assert not ok("IE00B4ND3602", "iShares Physical Gold ETC", "Or", "ETC")    # physique : entre


def test_replication_and_distribution():
    assert ok("IE00B4WXJJ64", "iShares Core € Govt Bond Swap", "Obligations d'État")
    assert not ok("IE0002XZSHO1", "iShares MSCI World Swap PEA UCITS ETF", "Actions", cfi="CEOGES")  # swap OK en actions
    assert ok("IE0002XZSHO1", "iShares MSCI World Swap PEA UCITS ETF", "Actions") == ["capitalisation non confirmée"]
    assert ok("IE0002XZSHO1", "Fund X", "Actions", cfi="CEOIES") == ["part distribuante"]        # registre ESMA
    assert ok("IE000CNSFAR2", "Amundi Core MSCI World UCITS ETF Dist", "Actions")
    assert ok("IE00B4WXJJ64", "iShares Core € Govt Bond UCITS ETF", "Obligations d'État", dist="distribuant")
    assert not ok("IE000BI8OT95", "Amundi Core MSCI World UCITS ETF Acc", "Actions")


def test_hedging_label():
    assert criteria.hedging("iShares Physical Gold EUR Hedged ETC") == "Couvert EUR"
    assert criteria.hedging("Xtrackers II US Treasuries UCITS ETF (EUR Hedged)") == "Couvert EUR"
    assert criteria.hedging("Vanguard FTSE All-World") == "Non couvert"


def test_replication_label():
    assert criteria.replication(dict(name="Amundi PEA S&P 500", pea="true", category="Actions USA")).startswith("Synthétique")
    # Royaume-Uni + Suisse ≈ 35 % de MSCI Europe : un ETF PEA dessus est synthétique (justETF le confirme).
    assert criteria.replication(dict(name="Amundi PEA MSCI Europe", pea="true", category="Actions Europe")).startswith("Synthétique")
    assert criteria.replication(dict(name="Amundi CAC 40 UCITS ETF Acc", pea="true", category="Actions France")) == "Physique (présumé)"
    assert criteria.replication(dict(name="iShares Physical Gold ETC", asset_type="ETC", category="Or")) == "Physique"


def test_crypto_and_etn_never_enter():
    assert ok("GB00BLD4ZL17", "Xtrackers Galaxy Physical Bitcoin ETC", "Satellite", "ETC") == ["crypto exclue"]
    assert ok("DE000A3GXNV0", "VanEck Bitcoin ETN A", "Satellite") == ["crypto exclue"]
    assert ok("XS0000000000", "Some Commodity ETN", "Cyclique") == ["ETN : ni ETF ni ETC"]


def test_futures_etc_excluded_and_manual_replication():
    assert "ETC non adossé à du physique (contrats à terme ou swap)" in ok("DE000ETC0811", "SG ETC Gas Oil Future", "Cyclique")
    assert criteria.replication(dict(name="Invesco Energy S&P US Select Sector", replication_manual="synthétique")).startswith("Synthétique")


def test_professional_only_and_france():
    from etfbase.criteria import buyable_in_france
    assert buyable_in_france(dict(cfi="CEOGEQ", venues="Xetra")) is False      # réservé aux pros
    assert buyable_in_france(dict(cfi="CEOGES", venues="Milan")) is True          # plateforme européenne
    assert buyable_in_france(dict(cfi="", venues="SIX Suisse")) is True           # Suisse
    assert buyable_in_france(dict(cfi="CEOGES", venues="Paris, Milan")) is True
    assert buyable_in_france(dict(cfi="", venues="")) is None


def test_non_european_and_leveraged_never_enter():
    assert ok("JP3027650005", "NEXT FUNDS Nikkei 225 Leveraged Index ETF", "Actions")
    assert any("hors d'Europe" in r for r in ok("JP3027630007", "NEXT FUNDS TOPIX ETF", "Actions", cfi="CEOGES"))
    assert ok("IE00B4L5Y983", "iShares Core MSCI World UCITS ETF USD (Acc)", "Actions", cfi="CEOGES") == []


def test_mixed_cfi_french_fund_read_from_official_name():
    from etfbase.criteria import distribution
    row = {"asset_type": "ETF", "cfi": "CEOJEU", "name": "Amundi PEA MSCI Europe UCITS ETF",
           "official_name": "AMUNDI PEA MSCI EUROPE UCITS ETF ACC"}
    assert distribution(row) is True
    row["official_name"] = "BNP PARIBAS EASY STOXX EUROPE 600 UCITS ETF EUR C"
    assert distribution(row) is True
    row["official_name"] = "SOME FUND UCITS ETF DIST"
    assert distribution(row) is False
    row["official_name"] = ""
    assert distribution(row) is None


def test_pea_word_not_letters():
    from etfbase.criteria import is_pea_name
    assert is_pea_name("Amundi PEA S&P 500 UCITS ETF Acc") and is_pea_name("iShares MSCI World Swap PEA UCITS ETF")
    assert not is_pea_name("iShares European Property Yield UCITS ETF")
