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
import re

import yaml

from . import CONFIG, DATA, REPORTS, pool

FIELDS = ["category", "envelope", "rank", "isin", "name", "score", "ter", "aum_m", "age_years",
          "perf_1y", "perf_3y_ann", "vol_1y", "max_drawdown_5y", "source", "why", "excluded_reason"]


def candidates(rows):
    """Les lignes affichables de pool.build(), au format du classement."""
    return [dict(isin=r["isin"], name=r["name"], category=r["category"], ter=r.get("ter"),
                 region=r.get("region", ""), pea=bool(r.get("pea")), status=r.get("status", "active"),
                 aum=r.get("aum_eur"), age=r.get("age_years"), perf_1y=r.get("perf_1y"),
                 perf_3y_ann=r.get("perf_3y_ann"), vol_1y=r.get("vol_1y"), max_drawdown_5y=r.get("max_drawdown_5y"),
                 auto_status=r.get("auto_status", ""), source=r.get("source", ""))
            for r in rows if not r["gate"] and r.get("status") == "active"]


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


def exclusion(p):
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


def select(pool, keep=3, rule=None):
    rule = rule or load_rule()
    rows, excluded = [], []
    for p in pool:
        p["excluded_reason"] = exclusion(p)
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
    previous = _read_previous()
    rows, excluded = select(candidates(pool.build()))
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
