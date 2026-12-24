"""La liste unique des ETF, construite UNE fois et utilisée par la sélection ET par le site.

base curée (data/etfs.csv) + ETF découverts (data/candidates.csv)
  → données de marché et registre ESMA → critères permanents (config/criteres.yml)
  → encours minimal → une seule part par fonds.

Chaque ligne porte `gate` : la liste des raisons de son exclusion (vide = affichée).
Avoir une seule construction garantit qu'un gagnant est toujours visible dans le tableau et
qu'un ETF du tableau peut toujours gagner.
"""
import datetime as dt
import json

import yaml

from . import CONFIG, DATA
from .criteria import is_pea_name
from .fx import aum_eur as _aum_eur
from .isin import domicile
from .model import load_curated, load_metrics

NUM = ["ter", "last_price", "aum", "aum_eur", "perf_1m", "perf_5y", "perf_10y", "perf_10y_ann", "perf_1y", "perf_3y_ann", "perf_5y_ann", "vol_1y",
       "max_drawdown_5y", "avg_volume_3m"]


BASE_VENUES = {}
BASELINE = ""
ISSUERS = yaml.safe_load((CONFIG / "issuers.yml").read_text(encoding="utf-8")) or {}
GUESS = [("ISHS", "iShares"), ("ISHARES", "iShares"), ("AMUNDI", "Amundi"), ("AM.", "Amundi"), ("XTR", "Xtrackers"),
         ("VANGUARD", "Vanguard"), ("VANG", "Vanguard"), ("INVESCO", "Invesco"), ("SPDR", "SPDR"), ("SSGA", "SPDR"),
         ("WISDOMTREE", "WisdomTree"), ("HSBC", "HSBC"), ("BNP", "BNP Paribas"), ("FRANKLIN", "Franklin"),
         ("VANECK", "VanEck"), ("GLOBAL X", "Global X"), ("L&G", "L&G"), ("L+G", "L&G"), ("LEGAL", "L&G")]




def manual_aum_fresh(date, today=None):
    """Un encours saisi à la main n'est utilisé que pendant 18 mois (voir validate.MANUAL_AUM_MAX_DAYS)."""
    from .validate import MANUAL_AUM_MAX_DAYS
    try:
        return ((today or dt.date.today()) - dt.date.fromisoformat(date)).days <= MANUAL_AUM_MAX_DAYS
    except (TypeError, ValueError):
        return False


def guess_issuer(name):
    up = name.upper()
    return next((iss for key, iss in GUESS if up.startswith(key) or f" {key}" in f" {up}"), "")


def links(isin, issuer):
    from urllib.parse import quote
    cfg = ISSUERS.get(issuer, {})
    if cfg.get("direct"):
        issuer_url = cfg["direct"].format(isin=isin)
    else:
        q = f"\\ {isin} site:{cfg['domain']}" if cfg.get("domain") else f"\\ {isin} ETF factsheet"
        issuer_url = "https://duckduckgo.com/?q=" + quote(q)
    return {"issuer_url": issuer_url, "issuer_direct": bool(cfg.get("direct")),
            "justetf_url": f"https://www.justetf.com/fr/etf-profile.html?isin={isin}"}


def _json(path, default):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (FileNotFoundError, ValueError):
        return default





def share_currency(row):
    """Devise de la part : registre ESMA (FIRDS) d'abord, puis ta base, puis la devise écrite dans le nom."""
    import re
    if row.get("currency"):
        return row["currency"]
    if row.get("source") == "base" and row.get("fund_currency"):
        return row["fund_currency"]
    found = re.findall(r"(?<![A-Z])(USD|EUR|GBP|CHF|JPY)(?![A-Z])", (row.get("name") or "").upper())
    return found[-1] if found else ""


def m_aum(metrics, isin):
    v = metrics.get(isin, {}).get("aum", "")
    return float(v) if v not in ("", None) else None


def build():
    global BASE_VENUES, BASELINE
    from .model import load_candidates as _lc
    _f = sorted(c["found_on"] for c in _lc() if c.get("found_on"))
    BASELINE = _f[0] if _f else ""
    BASE_VENUES = _json(DATA / "base_venues.json", {})
    metrics = load_metrics()
    rows = []
    for r in load_curated():
        row = dict(r)
        row.update(metrics.get(r["isin"], {}))
        row["domicile"] = domicile(r["isin"])
        row["pea"] = r["pea"] == "true"
        for k in NUM:
            v = row.get(k, "")
            row[k] = float(v) if v not in ("", None) else None
        row["source"] = "base"
        row.update(BASE_VENUES.get(r["isin"], {}))
        row["aum_eur"] = _aum_eur(m_aum(metrics, r["isin"]), r["name"], r.get("fund_currency"))
        row["aum_source"] = "Yahoo Finance, converti en euros" if row["aum_eur"] is not None else ""
        # Un encours vérifié et daté dans ta base passe AVANT Yahoo (qui confond parfois avec le fonds américain).
        if r.get("aum_manual_eur") and manual_aum_fresh(r.get("aum_manual_date")):
            row["aum_eur"] = float(r["aum_manual_eur"])      # saisi dans ta base (date dans aum_manual_date)
            row["aum_source"] = f"saisi dans la base le {r.get('aum_manual_date', '')}"
        row.update(links(r["isin"], r["issuer"]))
        rows.append(row)
    from .model import load_candidates
    known = {x["isin"] for x in rows}
    for c in load_candidates():
        if c["isin"] in known or not c.get("suggested_category"):
            continue
        row = {k: c.get(k, "") for k in ("isin", "name", "aum", "history_start", "perf_1m", "perf_1y", "perf_3y_ann",
                                          "venues", "sources", "enriched_on", "cfi", "currency", "official_name",
                                          "perf_5y", "perf_10y", "perf_10y_ann",
                                          "vol_1y", "max_drawdown_5y", "yahoo_symbol", "found_on")}
        issuer = guess_issuer(c["name"])
        row.update(category=c["suggested_category"], ticker=c.get("mnemonic", ""), issuer=issuer,
                   asset_type="ETF", fund_currency="", region="", ter=c.get("ter", ""), status="active",
                   comment="", source="auto",
                   domicile=domicile(c["isin"]), pea=is_pea_name(c["name"]))
        row["aum_eur"] = _aum_eur(c.get("aum"), c["name"], "")
        row["aum_source"] = "Yahoo Finance, converti en euros" if row["aum_eur"] is not None else ""
        row.update(links(c["isin"], issuer))
        for k in NUM:
            v = row.get(k, "")
            row[k] = float(v) if v not in ("", None) else None
        rows.append(row)
    # 1) Critères permanents (config/criteres.yml) : filtre d'entrée, AVANT l'anti-doublon,
    #    pour qu'une part distribuante exclue ne masque pas la part capitalisante du même fonds.
    from . import criteria
    crit = criteria.load()
    for row in rows:
        row["distribution_manual"] = row.get("distribution", "")
        row["replication_manual"] = row.get("replication", "") if row.get("source") == "base" else ""
        acc = criteria.distribution(row)
        row["distribution"] = "Capitalisant" if acc else ("Distribuant" if acc is False else "À vérifier")
        row["hedging"] = criteria.hedging(row.get("name"))
        row["gate"] = criteria.check(row, crit)
        # Encours : critère dynamique, recalculé à chaque passage (pas de liste noire).
        floor = crit.get("encours_min_eur") or 0
        if floor and row.get("aum_eur") is None:
            row["gate"].append("encours inconnu : en attente de données")
        elif floor and row["aum_eur"] < floor:
            row["gate"].append(f"encours {row['aum_eur'] / 1e6:.0f} M€ < {floor / 1e6:.0f} M€ (réexaminé à chaque mise à jour)")
        row["distribution_source"] = criteria.distribution_source(row)
        row["currency"] = share_currency(row)
        if row.get("asset_type") not in ("ETF", "ETC") and "type" not in " ".join(row["gate"]):
            row["gate"].append("type ni ETF ni ETC")
        row["replication"] = criteria.replication(row)
    passed = [r for r in rows if not r["gate"]]
    excluded = [r for r in rows if r["gate"]]
    # 2) Anti-doublon : une seule ligne par fonds ; les autres parts sont listées sur la ligne gardée.
    from .dedupe import dedupe
    passed, others = dedupe(passed)
    rows = passed + excluded
    for row in rows:
        row["other_classes"] = others.get(row["isin"], [])
        found = row.get("found_on")
        row["is_new"] = bool(found) and found > BASELINE and (dt.date.today() - dt.date.fromisoformat(found)).days <= 30
    for row in rows:
        start = row.get("history_start")
        row["age_years"] = round((dt.date.today() - dt.date.fromisoformat(start)).days / 365.25, 1) if start else None
    return rows
