"""Sélection automatique : le meilleur ETF de chaque catégorie, pour le compte-titres et pour le PEA.

Usage : python -m etfbase.select
Règle (config/selection.yml) :
1. Seuls entrent les ETF qui remplissent les critères permanents (config/criteres.yml).
2. Le plus DIVERSIFIÉ gagne : un ETF régional doit être diversifié par secteur, un ETF
   sectoriel doit être diversifié par région (monde > plusieurs pays > un pays).
3. À diversification égale, le PLUS GROS FONDS gagne. Encours inconnu = classé après.
4. Un gagnant CTO par catégorie, et un gagnant PEA quand un ETF éligible existe.
   Les deux suivants sont gardés comme remplaçants si le gagnant ferme.
"""
import csv
import datetime as dt
import math
from . import DATA, REPORTS
from . import lada
from .isin import domicile, is_valid_isin
from .model import load_curated, load_metrics, load_candidates

FIELDS = ["category", "envelope", "rank", "isin", "name", "score", "ter", "aum_m", "age_years",
          "perf_1y", "perf_3y_ann", "vol_1y", "max_drawdown_5y", "source", "why", "excluded_reason"]


BASE = {}


from .criteria import is_pea_name


def _f(v):
    try:
        return float(v) if v not in ("", None) else None
    except ValueError:
        return None


def _age_years(m, today):
    start = m.get("history_start")
    if not start:
        return None
    return (today - dt.date.fromisoformat(start)).days / 365.25


def build_pool(today=None):
    global BASE
    import json
    try:
        BASE = json.loads((DATA / "base_venues.json").read_text(encoding="utf-8"))
    except (FileNotFoundError, ValueError):
        BASE = {}
    today = today or dt.date.today()
    from .fx import aum_eur
    metrics = load_metrics()
    pool = []
    for r in load_curated():
        m = metrics.get(r["isin"], {})
        pool.append(dict(isin=r["isin"], name=r["name"], category=r["category"], ter=_f(r["ter"]),
                         distribution_manual=r.get("distribution", ""), region=r.get("region", ""),
                         cfi=BASE.get(r["isin"], {}).get("cfi", ""), venues=BASE.get(r["isin"], {}).get("venues", ""),
                         official_name=BASE.get(r["isin"], {}).get("official_name", ""),
                         fund_currency=r.get("fund_currency", ""),
                         pea=r["pea"] == "true", status=r["status"], asset_type=r["asset_type"],
                         aum=(_f(r.get("aum_manual_eur")) if _f(r.get("aum_manual_eur")) is not None
                              else aum_eur(_f(m.get("aum")), r["name"], r.get("fund_currency"))), age=_age_years(m, today), perf_3y_ann=_f(m.get("perf_3y_ann")),
                         perf_1y=_f(m.get("perf_1y")), vol_1y=_f(m.get("vol_1y")),
                         max_drawdown_5y=_f(m.get("max_drawdown_5y")),
                         auto_status=m.get("auto_status", ""), source="base"))
    known = {p["isin"] for p in pool}
    for c in load_candidates():
        if c["isin"] in known or not is_valid_isin(c["isin"]) or not c.get("suggested_category"):
            continue
        name = c.get("name", "")
        pool.append(dict(isin=c["isin"], name=name, category=c["suggested_category"], ter=_f(c.get("ter")),
                         pea=is_pea_name(name), status="active",
                         asset_type="ETF US" if domicile(c["isin"]) == "US" else "ETF",
                         aum=aum_eur(_f(c.get("aum")), name, ""), age=_age_years(c, today), perf_3y_ann=_f(c.get("perf_3y_ann")),
                         perf_1y=_f(c.get("perf_1y")), vol_1y=_f(c.get("vol_1y")),
                         max_drawdown_5y=_f(c.get("max_drawdown_5y")), auto_status="", source="auto (Xetra)",
                         cfi=c.get("cfi", ""), venues=c.get("venues", ""), official_name=c.get("official_name", "")))
    # Critères permanents d'abord, puis anti-doublon (une seule part par fonds).
    from . import criteria
    from .dedupe import dedupe
    crit, cfg = criteria.load(), lada.load_cfg()
    floor = crit.get("encours_min_eur") or 0
    pool = [p for p in pool if not criteria.check(p, lada.role_of(p["category"], cfg, p["isin"]), crit)
            and (not floor or (p["aum"] is not None and p["aum"] >= floor))]
    kept, _ = dedupe(pool)
    return kept


import re
import yaml
from . import CONFIG


def load_rule():
    return yaml.safe_load((CONFIG / "selection.yml").read_text(encoding="utf-8"))


def _has(name, words):
    up = f" {(name or '').upper()} "
    return any(re.search(rf"(?<![A-Z0-9]){re.escape(w.strip().upper())}(?![A-Z0-9])", up) for w in words)


def diversification(p, rule):
    """Renvoie (niveau, libellé). Plus le niveau est haut, plus l'ETF est diversifié."""
    cat, name = p["category"], p["name"]
    if cat in rule["sector"]:
        region = p.get("region") or ""
        if region:
            lvl = rule["region_levels"].get(region, 0)
        elif _has(name, rule["world_words"]):
            lvl = 2
        elif _has(name, rule["single_country_words"]):
            lvl = 0
        elif _has(name, rule["multi_region_words"]):
            lvl = 1
        else:
            # Aucun pays ni zone dans le nom : un ETF thématique UCITS couvre alors presque toujours
            # le monde entier (ex. « iShares Automation & Robotics »). Le dire « non précisé » le
            # faisait perdre à tort contre un fonds plus petit.
            return 2, "secteur diversifié mondialement (présumé : aucune zone dans le nom)"
        return lvl, {2: "secteur diversifié mondialement", 1: "secteur diversifié sur une zone",
                     0: "secteur concentré sur un pays"}[lvl]
    if cat in rule["regional"]:
        if _has(name, rule["concentrated_words"]):
            return 0, "concentré sur un secteur, un thème ou un style"
        return 1, "diversifié sur tous les secteurs"
    return 0, ""


def exclusion(p, cfg):
    if p["status"] != "active":
        return f"statut {p['status']}"
    if p["auto_status"] == "introuvable":
        return "introuvable lors des dernières mises à jour"
    return ""


def rank_group(group, rule):
    for g in group:
        g["div_level"], g["div_label"] = diversification(g, rule)
        size = f"encours {g['aum'] / 1e6:,.0f} M".replace(",", " ") if g["aum"] else "encours inconnu"
        g["why"] = " · ".join(x for x in (g["div_label"], size) if x)
        g["score"] = g["div_level"]
    return sorted(group, key=lambda g: (-g["div_level"], -(g["aum"] or -1), g["ter"] if g["ter"] is not None else 9))


def select(pool, cfg, keep=3, rule=None):
    rule = rule or load_rule()
    rows, excluded = [], []
    for p in pool:
        p["excluded_reason"] = exclusion(p, cfg)
        if p["excluded_reason"]:
            excluded.append(p)
    alive = [p for p in pool if not p["excluded_reason"]]
    for env in ("CTO", "PEA"):
        for cat in sorted({p["category"] for p in alive}):
            group = [dict(p) for p in alive if p["category"] == cat and (env == "CTO" or p["pea"])]
            for rank, g in enumerate(rank_group(group, rule)[:keep], start=1):
                rows.append(dict(category=cat, envelope=env, rank=rank, isin=g["isin"], name=g["name"],
                                 score=g["score"], ter=g["ter"],
                                 aum_m=round(g["aum"] / 1e6) if g["aum"] else "",
                                 age_years=round(g["age"], 1) if g["age"] is not None else "",
                                 perf_1y=g["perf_1y"], perf_3y_ann=g["perf_3y_ann"], vol_1y=g["vol_1y"],
                                 max_drawdown_5y=g["max_drawdown_5y"], source=g["source"],
                                 why=g["why"], excluded_reason=""))
    return rows, excluded


def _read_previous():
    path = DATA / "selection.csv"
    if not path.exists():
        return {}
    with open(path, newline="", encoding="utf-8") as f:
        return {(r["category"], r["envelope"]): r for r in csv.DictReader(f) if r["rank"] == "1"}


def main():
    cfg = lada.load_cfg()
    previous = _read_previous()
    rows, excluded = select(build_pool(), cfg)
    with open(DATA / "selection.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader()
        w.writerows(rows)
    changes = []
    for r in rows:
        if r["rank"] != 1:
            continue
        old = previous.get((r["category"], r["envelope"]))
        if old and old["isin"] != r["isin"]:
            changes.append(f"- **{r['category']} ({r['envelope']})** : {old['name']} → **{r['name']}** ({r['why']})")
        elif not old and previous:
            changes.append(f"- **{r['category']} ({r['envelope']})** : nouvelle sélection **{r['name']}**")
    winners = [r for r in rows if r["rank"] == 1]
    lines = ["# Sélection automatique", "",
             f"{len(winners)} gagnants : {sum(r['envelope'] == 'CTO' for r in winners)} pour le compte-titres, "
             f"{sum(r['envelope'] == 'PEA' for r in winners)} pour le PEA. "
             "Règle : le plus diversifié, puis le plus gros fonds (config/selection.yml).", ""]
    if changes:
        lines += ["## Changements de n° 1 depuis la dernière fois", ""] + changes + [""]
    REPORTS.mkdir(exist_ok=True)
    (REPORTS / "selection.md").write_text("\n".join(lines), encoding="utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
