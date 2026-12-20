import datetime as dt
from etfbase import lada, select

CFG = lada.load_cfg()
TODAY = dt.date(2026, 12, 20)


def etf(isin, cat, aum, name="Fund", pea=False, ter=0.2):
    return dict(isin=isin, name=name, category=cat, ter=ter, pea=pea, status="active", asset_type="ETF",
                aum=aum, age=5, perf_3y_ann=5, perf_1y=5, vol_1y=15, max_drawdown_5y=-20,
                auto_status="", source="base")


def winners(pool):
    rows, _ = select.select(pool, CFG)
    return {(r["category"], r["envelope"]): r for r in rows if r["rank"] == 1}


def test_regional_prefers_sector_diversified_then_biggest():
    w = winners([
        etf("A", "Actions USA", 9e9, "iShares S&P 500 Information Technology Sector"),   # concentré
        etf("B", "Actions USA", 5e9, "Vanguard S&P 500"),
        etf("C", "Actions USA", 8e9, "iShares Core S&P 500"),
        etf("P", "Actions USA", 1e9, "Amundi PEA S&P 500", pea=True),
    ])
    assert w[("Actions USA", "CTO")]["isin"] == "C"      # diversifié et plus gros
    assert w[("Actions USA", "PEA")]["isin"] == "P"      # seul éligible PEA


def test_sector_prefers_world_then_biggest():
    w = winners([
        etf("US", "Énergie fossile (pétrole & gaz)", 9e9, "iShares S&P 500 Energy Sector"),
        etf("EU", "Énergie fossile (pétrole & gaz)", 2e9, "iShares MSCI Europe Energy Sector"),
        etf("W", "Énergie fossile (pétrole & gaz)", 1e9, "Xtrackers MSCI World Energy"),
    ])
    assert w[("Énergie fossile (pétrole & gaz)", "CTO")]["isin"] == "W"
    assert "mondialement" in w[("Énergie fossile (pétrole & gaz)", "CTO")]["why"]


def test_unknown_aum_ranks_last_and_no_pea_winner_if_none():
    w = winners([etf("X", "Or", None, "Gold A"), etf("Y", "Or", 2e9, "Gold B")])
    assert w[("Or", "CTO")]["isin"] == "Y" and ("Or", "PEA") not in w


def test_thematic_uses_base_region_before_name():
    rule = select.load_rule()
    assert select.diversification(dict(category="Spatial", name="VanEck Space Innovators", region="Monde"), rule)[0] == 2
    assert select.diversification(dict(category="Génomique & santé", name="Invesco NASDAQ Biotech", region=""), rule)[0] == 0
    assert "non précisée" in select.diversification(dict(category="Spatial", name="Some Space Fund", region=""), rule)[1]
