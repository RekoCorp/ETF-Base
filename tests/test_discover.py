import sys
from etfbase import discover, model


def test_new_only_calls_yahoo_only_for_unseen_etfs(monkeypatch, tmp_path):
    listed = {
        "IE00B4L5Y983": {"name": "ISHSIII-CORE MSCI WLD DLA", "mnemonic": "EUNL"},   # déjà connu
        "IE000BI8OT95": {"name": "AMUNDI CORE MSCI WORLD ACC", "mnemonic": "MWRD"},  # nouveau
    }
    previous = [{"isin": "IE00B4L5Y983", "name": "iShares Core MSCI World UCITS ETF USD (Acc)",
                 "mnemonic": "EUNL", "suggested_category": "Actions Monde", "found_on": "2026-12-01",
                 "perf_1y": "12.0", "aum": "9e10", "ter": "0.2"},
                {"isin": "IE00B0M62Q58", "name": "Fermé", "mnemonic": "X", "suggested_category": "Actions Monde",
                 "found_on": "2026-11-01"}]
    calls, saved = [], {}
    monkeypatch.setattr(discover.xetra, "load_etps", lambda cfg: listed)
    monkeypatch.setattr(discover.euronext, "load_etfs", lambda: (_ for _ in ()).throw(RuntimeError("vide")))
    monkeypatch.setattr(discover.market, "fetch", lambda syms, period: calls.append(syms) or {"perf_1y": 5.0})
    monkeypatch.setattr(discover, "load_curated", lambda: [])
    monkeypatch.setattr(discover, "load_candidates", lambda: previous)
    monkeypatch.setattr(discover, "save_candidates", lambda rows: saved.setdefault("rows", rows))
    monkeypatch.setattr("etfbase.REPORTS", tmp_path)
    monkeypatch.setattr(sys, "argv", ["discover", "--new-only"])
    discover.main()
    rows = {r["isin"]: r for r in saved["rows"]}
    assert len(calls) == 1 and "MWRD" in calls[0][0]                 # Yahoo seulement pour le nouveau
    assert rows["IE00B4L5Y983"]["perf_1y"] == "12.0"                 # l'ancien garde ses données
    assert rows["IE00B4L5Y983"]["name"].startswith("iShares Core")
    assert "IE00B0M62Q58" not in rows                                 # plus coté : retiré
    report = (tmp_path / "discovery.md").read_text(encoding="utf-8")
    assert "Nouveaux ETF" in report and "Retirés" in report
