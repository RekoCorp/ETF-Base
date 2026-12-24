import sys
from etfbase import discover


def run(monkeypatch, tmp_path, firds_list, xetra_list, previous, argv):
    calls, saved = [], {}
    monkeypatch.setattr(discover.firds, "load_etfs", lambda: firds_list)
    monkeypatch.setattr(discover.xetra, "load_etps", lambda cfg: xetra_list)
    monkeypatch.setattr(discover.euronext, "load_etfs", lambda: (_ for _ in ()).throw(RuntimeError("vide")))
    monkeypatch.setattr(discover.six, "load_etfs", lambda: {})
    monkeypatch.setattr(discover.market, "fetch", lambda syms, period: calls.append(list(syms)) or {"perf_1y": 5.0})
    monkeypatch.setattr(discover.market, "resolve_symbols", lambda isin: [isin[:4] + ".PA"])
    monkeypatch.setattr(discover, "load_curated", lambda: [{"isin": "IE00B4ND3602"}])
    monkeypatch.setattr(discover, "load_candidates", lambda **k: previous)
    monkeypatch.setattr(discover, "save_candidates", lambda rows: saved.setdefault("rows", rows))
    monkeypatch.setattr("etfbase.REPORTS", tmp_path)
    monkeypatch.setattr("etfbase.DATA", tmp_path)   # ne jamais écrire dans les vraies données
    monkeypatch.setattr(sys, "argv", ["discover"] + argv)
    discover.main()
    return {r["isin"]: r for r in saved["rows"]}, calls


FIRDS = {
    "IE00B4L5Y983": {"name": "iShares Core MSCI World UCITS ETF USD (Acc)", "venues": {"XETR", "XAMS"}},
    "FR001400U5Q4": {"name": "Amundi PEA MSCI World UCITS ETF", "venues": {"XPAR"}},           # Paris seul
    "IE00BKX55T58": {"name": "Vanguard FTSE Developed World UCITS ETF Distributing", "venues": {"XETR"}},
    "IE00B4ND3602": {"name": "iShares Physical Gold ETC", "venues": {"XETR"}},                  # déjà en base
    "XS0000000000": {"name": "Some Bitcoin ETN", "venues": {"XETR"}},
}
XETRA = {"IE00B4L5Y983": {"name": "ISHSIII-CORE MSCI WLD DLA", "mnemonic": "EUNL"}}


def test_sources_merged_by_isin_and_free_filters(monkeypatch, tmp_path):
    rows, calls = run(monkeypatch, tmp_path, FIRDS, XETRA, [], ["--budget", "10"])
    assert set(rows) == {"IE00B4L5Y983", "FR001400U5Q4"}             # distribuant, crypto, base : écartés
    world = rows["IE00B4L5Y983"]
    assert world["sources"] == "FIRDS+Xetra" and world["venues"] == "Amsterdam, Xetra"
    assert world["name"].startswith("iShares Core MSCI World")       # nom complet FIRDS, pas l'abréviation
    assert ["EUNL.DE", "EUNL.F"] in calls                             # code Xetra utilisé
    assert ["FR00.PA"] in calls                                       # ETF Paris seul : symbole retrouvé par ISIN


def test_budget_new_first_then_oldest(monkeypatch, tmp_path):
    previous = [{"isin": "IE00B4L5Y983", "name": "iShares Core MSCI World UCITS ETF USD (Acc)",
                 "suggested_category": "Actions Monde", "found_on": "2026-12-01", "enriched_on": "2026-12-15",
                 "perf_1y": "12.0"}]
    rows, calls = run(monkeypatch, tmp_path, FIRDS, XETRA, previous, ["--budget", "1"])
    assert calls == [["FR00.PA"]]                                     # le nouveau passe avant l'ancien
    assert rows["IE00B4L5Y983"]["perf_1y"] == "12.0"                  # l'ancien garde ses données
    report = (tmp_path / "discovery.md").read_text(encoding="utf-8")
    assert "FIRDS 5" in report and "Euronext indisponible" in report


def test_ex_china_leaves_china_category():
    from etfbase.discover import match_category
    import yaml
    from etfbase import CONFIG
    cats = yaml.safe_load((CONFIG / "categories.yml").read_text(encoding="utf-8"))["categories"]
    assert match_category("iShares MSCI China UCITS ETF", cats) == "Actions Chine"
    assert match_category("iShares MSCI EM ex China UCITS ETF", cats) != "Actions Chine"


def test_currency_and_space_words_do_not_mislead():
    from etfbase.discover import match_category
    import yaml
    from etfbase import CONFIG
    cats = yaml.safe_load((CONFIG / "categories.yml").read_text(encoding="utf-8"))["categories"]
    assert match_category("Fidelity Japan Equity Research Enhanced UCITS ETF JPY Acc", cats) == "Actions Japon"
    assert match_category("iShares Global Aerospace & Defence UCITS ETF", cats) != "Spatial"
    assert match_category("VanEck Space Innovators UCITS ETF", cats) == "Spatial"


def test_word_after_ex_never_classifies():
    from etfbase.discover import match_category
    import yaml
    from etfbase import CONFIG
    cats = yaml.safe_load((CONFIG / "categories.yml").read_text(encoding="utf-8"))["categories"]
    assert match_category("Amundi Bloomberg Equal-weight Commodity ex Agriculture", cats) != "Agriculture"
    assert match_category("Xtrackers MSCI World ex USA UCITS ETF", cats) == "Actions Monde Ex USA"
    assert match_category("Dimensional Global Ex U.S Core Equity", cats) == "Actions Monde Ex USA"


def test_failed_yahoo_answer_never_erases_known_data(monkeypatch, tmp_path):
    previous = [{"isin": "IE00B4L5Y983", "name": "iShares Core MSCI World UCITS ETF USD (Acc)",
                 "found_on": "2026-12-01", "enriched_on": "2026-12-01", "aum": "100000000000",
                 "yahoo_symbol": "EUNL.DE", "perf_1y": "12.0"}]
    import time
    monkeypatch.setattr(time, "sleep", lambda s: None)
    run(monkeypatch, tmp_path, FIRDS, XETRA, previous, ["--budget", "10"])   # prépare les doublures
    monkeypatch.setattr(discover.market, "fetch", lambda syms, period: {})  # puis Yahoo muet
    saved = {}
    monkeypatch.setattr(discover, "save_candidates", lambda r: saved.setdefault("rows", r))
    discover.main()
    world = {r["isin"]: r for r in saved["rows"]}["IE00B4L5Y983"]
    assert world["aum"] == "100000000000" and world["yahoo_symbol"] == "EUNL.DE" and world["perf_1y"] == "12.0"


def test_us_funds_never_reach_yahoo():
    from etfbase.discover import EUROPE_DOMICILES
    assert "US" not in EUROPE_DOMICILES and {"IE", "LU", "FR", "DE", "CH", "JE", "XS"} <= EUROPE_DOMICILES


def test_partial_yahoo_answer_keeps_known_fund_size():
    from etfbase.model import merge_known
    old = {"aum": "5000000000", "perf_1y": "10.0", "yahoo_symbol": "EUNL.DE"}
    fresh = {"aum": "", "perf_1y": "12.0", "yahoo_symbol": "EUNL.DE", "vol_1y": "14.0"}
    out = merge_known(old, fresh)
    assert out["aum"] == "5000000000"           # Yahoo a omis l'encours : on garde le connu
    assert out["perf_1y"] == "12.0" and out["vol_1y"] == "14.0"   # le neuf non vide remplace
