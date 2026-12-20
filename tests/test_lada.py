import datetime as dt
import numpy as np
import pandas as pd
from etfbase import lada

CFG = lada.load_cfg()


def test_roles():
    assert lada.role_of("Or", CFG) == "Or"
    assert lada.role_of("Semi-conducteurs & IA", CFG) == "Satellite"   # thématique = satellite
    assert lada.role_of("Cuivre", CFG) == "Cyclique"


def test_support_checks_flags_small_young_fund():
    row = {"category": "Spatial", "ter": "0.75"}
    m = {"aum": "9000000", "history_start": "2025-06-01"}
    p, n, fails, _ = lada.support_checks(row, m, CFG, today=dt.date(2026, 12, 20))
    assert (p, n) == (0, 2) and len(fails) == 2        # TER non évalué : pas une brique


def test_support_checks_core_ter():
    row = {"category": "Actions USA", "ter": "0.35"}
    p, n, fails, unknown = lada.support_checks(row, {}, CFG)
    assert (p, n) == (0, 1) and "encours" in unknown


def test_ma_signal_and_quadrant():
    idx = pd.date_range("2010-01-01", periods=2500, freq="B")
    up = pd.Series(np.linspace(1, 3, 2500), index=idx)
    down = pd.Series(np.linspace(3, 1, 2500), index=idx)
    g, i = lada.ma_signal(up, 1834, 3), lada.ma_signal(down, 1834, 3)
    assert g["state"] == "au-dessus" and i["state"] == "en dessous"
    assert lada.classify(g, i)["quadrant"] == 1
    assert lada.ma_signal(up.iloc[:100], 1834, 3) is None


def test_dashboard_bands_crypto_and_holes():
    pos = [{"name": "W", "role": "Actions", "value_eur": 60, "symbol": "WPEA.PA"},
           {"name": "E", "role": "Crypto", "value_eur": 10, "symbol": "ETH-EUR"},
           {"name": "Or", "role": "Or", "value_eur": 30, "symbol": "PPFB.DE"}]
    d = lada.dashboard(pos, CFG, [["W", "X", 0.95]])
    text = " | ".join(d["alerts"])
    assert "Actions : 60.0 %" in text and "Crypto : 10.0 %" in text
    assert "aucune ligne dans la brique « Cash »" in text
    assert "bitcoin = 0 %" in text and "Redondance" in text
    assert "Cash" in d["next_flow"] or "Obligations" in d["next_flow"]


def test_role_override():
    assert lada.role_of("Obligations mondiales", CFG, "IE00B4613386") == "Satellite"
    assert lada.role_of("Obligations mondiales", CFG, "IE00BG47KH54") == "Obligations d'État"
