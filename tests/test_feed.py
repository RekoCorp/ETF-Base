from etfbase import feed


def _rows(isin):
    return [{"isin": isin, "name": "ETF " + isin, "category": "Actions Monde", "picks": ["CTO#1"]}]


def test_winner_change_is_reported_and_fed(tmp_path, monkeypatch):
    monkeypatch.setattr(feed, "HISTORY", tmp_path / "h.json")
    feed.record(_rows("IE00B4L5Y983"), "2026-12-15")
    hist = feed.record(_rows("IE00BK5BQT80"), "2026-12-22")
    chg = feed.changes(hist, days=7, today="2026-12-22")
    assert [(c[1], c[2], c[3]["isin"], c[4]["isin"]) for c in chg] == [("Actions Monde", "CTO", "IE00B4L5Y983", "IE00BK5BQT80")]
    xml = feed.rss(_rows("IE00BK5BQT80"), hist)
    assert xml.startswith("<?xml") and "Nouveau meilleur Actions Monde" in xml and "IE00B4L5Y983" in xml


def test_old_history_is_pruned(tmp_path, monkeypatch):
    monkeypatch.setattr(feed, "HISTORY", tmp_path / "h.json")
    feed.record(_rows("A"), "2024-01-01")
    assert list(feed.record(_rows("B"), "2026-12-22")) == ["2026-12-22"]
