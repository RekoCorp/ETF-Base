"""Outils tirés de LA LADA : rôles (ch. 49), critères de support (ch. 69), régime (ch. 45/48),
règle de sortie de la poche cyclique (ch. 68) et tableau de bord avec bandes (ch. 51, annexe E).

Les fonctions « pures » (sans réseau) sont testées ; celles qui lisent Yahoo sont isolées.
"""
import datetime as dt
import yaml
from . import CONFIG


def load_cfg():
    return yaml.safe_load((CONFIG / "lada.yml").read_text(encoding="utf-8"))


def role_of(category, cfg, isin=None):
    if isin and isin in (cfg.get("role_overrides") or {}):
        return cfg["role_overrides"][isin]
    for role, cats in cfg["roles"].items():
        if category in cats:
            return role
    return "Satellite"


def support_checks(row, metric, cfg, today=None):
    """Chapitre 69. Renvoie (critères passés, critères évalués, liste des échecs).
    Un critère sans donnée n'est ni passé ni échoué : il est compté comme inconnu."""
    today = today or dt.date.today()
    s = cfg["support"]
    passed, evaluated, fails, unknown = 0, 0, [], []

    aum = metric.get("aum")
    if aum not in ("", None):
        evaluated += 1
        if float(aum) >= s["min_aum"]:
            passed += 1
        else:
            fails.append(f"encours {float(aum) / 1e6:.0f} M < {s['min_aum'] / 1e6:.0f} M")
    else:
        unknown.append("encours")

    start = metric.get("history_start")
    if start:
        evaluated += 1
        years = (today - dt.date.fromisoformat(start)).days / 365.25
        if years >= s["min_age_years"]:
            passed += 1
        else:
            fails.append(f"historique de cours {years:.1f} an(s) < {s['min_age_years']} ans")
    else:
        unknown.append("ancienneté")

    if role_of(row["category"], cfg, row.get("isin")) in s["ter_cap_roles"]:
        evaluated += 1
        if float(row["ter"]) < s["max_ter_core"]:
            passed += 1
        else:
            fails.append(f"TER {row['ter']} % ≥ {s['max_ter_core']} % pour une brique")
    return passed, evaluated, fails, unknown


def ma_signal(series, sessions, neutral_pct):
    """Position d'une série par rapport à sa moyenne mobile longue. None si historique trop court."""
    s = series.dropna()
    if len(s) < sessions:
        return None
    ma = s.rolling(sessions).mean()
    gap = float(s.iloc[-1] / ma.iloc[-1] - 1) * 100
    state = "proche" if abs(gap) < neutral_pct else ("au-dessus" if gap > 0 else "en dessous")
    return {"state": state, "gap_pct": round(gap, 1), "as_of": str(s.index[-1].date())}


QUADRANTS = {
    (True, False): (1, "Croissance désinflationniste", "Actions et obligations longues favorisées ; l'or souffre."),
    (True, True): (2, "Croissance inflationniste", "Or, matières premières et énergie favorisés ; obligations longues pénalisées."),
    (False, False): (3, "Ralentissement désinflationniste", "Obligations d'État longues et or protègent ; actions pénalisées."),
    (False, True): (4, "Ralentissement inflationniste (stagflation)", "Or, cash solide et actifs réels ; actions et obligations baissent ensemble."),
}


def classify(growth, inflation):
    """Croise les deux signaux (ch. 45). Une ligne « proche » = régime en transition."""
    if growth is None or inflation is None:
        return None
    if "proche" in (growth["state"], inflation["state"]):
        tilt = "Pondérations neutres : or 25 %, obligations 25 % (régime en transition)."
    elif inflation["state"] == "au-dessus":
        tilt = "Or vers le haut de sa fourchette (≤ 35 %), obligations vers le bas (≥ 15 %)."
    else:
        tilt = "Obligations vers le haut de leur fourchette (≤ 35 %), or vers le bas (≥ 15 %)."
    key = (growth["state"] != "en dessous", inflation["state"] == "au-dessus")
    num, name, text = QUADRANTS[key]
    return {"quadrant": num, "name": name, "meaning": text, "tilt": tilt,
            "growth": growth, "inflation": inflation}


def compute_regime(cfg):
    import pandas as pd
    from .sources import market
    p = cfg["regime_proxies"]
    s = {}
    for k, sym in p.items():
        h = market.history(sym, "max")
        if h is None:
            return None
        h.index = (h.index.tz_localize(None) if getattr(h.index, "tz", None) else h.index).normalize()
        s[k] = h
    df = pd.concat(s, axis=1, join="inner").dropna()
    df = df[(df > 0).all(axis=1)]
    growth = ma_signal(df["equities"] / df["oil"], cfg["ma_sessions"], cfg["neutral_zone_pct"])
    infl = ma_signal(df["gold"] / df["long_bonds"], cfg["ma_sessions"], cfg["neutral_zone_pct"])
    out = classify(growth, infl)
    if out:
        out["proxies"] = p
    return out


def dashboard(positions, cfg, corr_pairs=None):
    """Annexe E + ch. 51/54 : allocation réelle contre cible, alertes, action prioritaire."""
    total = sum(float(p.get("value_eur") or 0) for p in positions)
    if total <= 0:
        return None
    by_role = {}
    for p in positions:
        by_role[p["role"]] = by_role.get(p["role"], 0) + float(p.get("value_eur") or 0)
    band = cfg["rebalance_band_points"]
    rows, alerts = [], []
    for role, t in cfg["targets"].items():
        if role == "Immobilier":
            continue
        pct = by_role.get(role, 0) / total * 100
        drift = pct - t["target"]
        status = "ok"
        if pct > t["max"] + 1e-9:
            status = "au-dessus du plafond"
        elif pct < t["min"] - 1e-9:
            status = "sous le plancher"
        elif abs(drift) > band and t["target"] > 0:
            status = "bande franchie"
        if status != "ok":
            alerts.append(f"{role} : {pct:.1f} % ({status}, cible {t['target']} %, bornes {t['min']}–{t['max']} %)")
        rows.append({"role": role, "pct": round(pct, 1), "target": t["target"], "min": t["min"],
                     "max": t["max"], "status": status})
    # Test de trou (ch. 49)
    for brick in cfg["support"]["core_roles"]:
        if by_role.get(brick, 0) == 0:
            alerts.append(f"Test de trou : aucune ligne dans la brique « {brick} »")
    # Poche crypto (ch. 54)
    crypto = by_role.get("Crypto", 0)
    if crypto > 0:
        btc = sum(float(p.get("value_eur") or 0) for p in positions
                  if p["role"] == "Crypto" and p.get("symbol", "").upper().startswith("BTC"))
        share = btc / crypto * 100
        if share < cfg["crypto_btc_min_share"]:
            alerts.append(f"Crypto : bitcoin = {share:.0f} % de la poche (< {cfg['crypto_btc_min_share']} %)")
    # Test de redondance (ch. 49)
    for a, b, c in corr_pairs or []:
        if c >= cfg["redundancy_corr"]:
            alerts.append(f"Redondance : {a} et {b} corrélés à {c:.2f}, une seule ligne facturée deux fois")
    under = [r for r in rows if r["target"] > 0 and r["pct"] < r["target"]]
    action = (f"Prochain versement sur « {min(under, key=lambda r: r['pct'] - r['target'])['role']} » "
              "(rebalancement par les flux, ch. 51)") if under else "Aucune brique sous sa cible."
    return {"total_eur": round(total), "rows": rows, "alerts": alerts, "next_flow": action}
