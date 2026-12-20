import datetime as dt
from etfbase import lada, select

CFG = lada.load_cfg()
TODAY = dt.date(2026, 12, 20)


def etf(isin, cat, ter, aum, start="2015-01-01", pea=False, name="Fund", perf=5.0, vol=15.0):
    return dict(isin=isin, name=name, category=cat, ter=ter, pea=pea, status="active", asset_type="ETF",
                aum=aum, age=(TODAY - dt.date.fromisoformat(start)).days / 365.25, perf_3y_ann=perf,
                perf_1y=perf, vol_1y=vol, max_drawdown_5y=-20, auto_status="", source="base")


def test_filters_and_ranking():
    pool = [
        etf("A", "Actions USA", 0.07, 5e9, pea=False),
        etf("B", "Actions USA", 0.15, 9e9, pea=True),
        etf("C", "Actions USA", 0.05, 50e6),                     # trop petit → éliminé
        etf("D", "Actions USA", 0.30, 9e9),                      # TER brique trop élevé
        etf("E", "Actions USA", 0.03, 3e9, start="2025-06-01"),  # trop jeune
        etf("G1", "Or", 0.12, 9e9, name="iShares Physical Gold"),
        etf("G2", "Or", 0.09, 9e9, name="Gold Swap ETC"),        # non physique
    ]
    rows, excluded = select.select(pool, CFG)
    reasons = {p["isin"]: p["excluded_reason"] for p in excluded}
    assert set(reasons) == {"C", "D", "E", "G2"}
    win = {(r["category"], r["envelope"]): r["isin"] for r in rows if r["rank"] == 1}
    assert win[("Actions USA", "CTO")] == "A"     # moins cher, encours suffisant
    assert win[("Actions USA", "PEA")] == "B"     # seul éligible PEA
    assert win[("Or", "CTO")] == "G1"


def test_missing_data_is_neutral():
    pool = [etf("A", "Spatial", 0.5, None), etf("B", "Spatial", 0.6, None)]
    rows, _ = select.select(pool, CFG)
    assert [r["isin"] for r in rows if r["envelope"] == "CTO"][0] == "A"


def test_fallback_when_nobody_passes():
    pool = [etf("W", "Actions Monde", 0.20, 3e9, start="2024-06-01", pea=True),
            etf("X", "Actions Monde", 0.20, 3e9, pea=False)]
    rows, _ = select.select(pool, CFG)
    pea = [r for r in rows if r["envelope"] == "PEA"]
    assert pea[0]["isin"] == "W" and pea[0]["why"].startswith("faute de mieux")
    cto = [r for r in rows if r["envelope"] == "CTO"]
    assert cto[0]["isin"] == "X" and not cto[0]["excluded_reason"]
