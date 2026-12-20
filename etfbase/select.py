"""Sélection automatique : le meilleur ETF de chaque catégorie, pour le PEA et pour le compte-titres.

Usage : python -m etfbase.select
Entrées : data/etfs.csv (base) + data/metrics.csv (métriques) + data/candidates.csv (nouveaux
ETF repérés sur Xetra et enrichis par Yahoo). Sortie : data/selection.csv + reports/selection.md.

Méthode (LA LADA, ch. 69 : « choisir sur le seul TER est une violation ») :
1. Filtres éliminatoires : achetable par un particulier UE, actif, encours ≥ 100 M,
   historique ≥ 3 ans, TER < 0,25 % pour les briques sur indice large, réplication physique
   exigée pour l'or (ETC physique).
2. Score sur 100 entre survivants de la même catégorie : frais 40, encours 25 (risque de
   fermeture), ancienneté 10, performance nette 3 ans 15, volatilité 10.
   Une donnée manquante vaut la note médiane : elle ne fait ni gagner ni perdre.
3. Un gagnant par catégorie et par enveloppe ; les deux suivants sont gardés comme remplaçants,
   prêts si le gagnant ferme.
"""
import csv
import datetime as dt
import math
from . import DATA, REPORTS
from . import lada
from .isin import domicile, is_valid_isin
from .model import load_curated, load_metrics, load_candidates

WEIGHTS = {"ter": 40, "aum": 25, "age": 10, "perf_3y_ann": 15, "vol_1y": 10}
LOWER_IS_BETTER = {"ter", "vol_1y"}
FIELDS = ["category", "envelope", "rank", "isin", "name", "score", "ter", "aum_m", "age_years",
          "perf_1y", "perf_3y_ann", "vol_1y", "max_drawdown_5y", "source", "why", "excluded_reason"]
# Exclusions qui interdisent même un choix « faute de mieux ».
HARD = ("statut", "introuvable", "TER inconnu", "or non physique")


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
    today = today or dt.date.today()
    metrics = load_metrics()
    pool = []
    for r in load_curated():
        m = metrics.get(r["isin"], {})
        pool.append(dict(isin=r["isin"], name=r["name"], category=r["category"], ter=_f(r["ter"]),
                         distribution_manual=r.get("distribution", ""),
                         pea=r["pea"] == "true", status=r["status"], asset_type=r["asset_type"],
                         aum=_f(m.get("aum")), age=_age_years(m, today), perf_3y_ann=_f(m.get("perf_3y_ann")),
                         perf_1y=_f(m.get("perf_1y")), vol_1y=_f(m.get("vol_1y")),
                         max_drawdown_5y=_f(m.get("max_drawdown_5y")),
                         auto_status=m.get("auto_status", ""), source="base"))
    known = {p["isin"] for p in pool}
    for c in load_candidates():
        if c["isin"] in known or not is_valid_isin(c["isin"]) or not c.get("suggested_category"):
            continue
        name = c.get("name", "")
        pool.append(dict(isin=c["isin"], name=name, category=c["suggested_category"], ter=_f(c.get("ter")),
                         pea="PEA" in name.upper(), status="active",
                         asset_type="ETF US" if domicile(c["isin"]) == "US" else "ETF",
                         aum=_f(c.get("aum")), age=_age_years(c, today), perf_3y_ann=_f(c.get("perf_3y_ann")),
                         perf_1y=_f(c.get("perf_1y")), vol_1y=_f(c.get("vol_1y")),
                         max_drawdown_5y=_f(c.get("max_drawdown_5y")), auto_status="", source="auto (Xetra)"))
    # Critères permanents d'abord, puis anti-doublon (une seule part par fonds).
    from . import criteria
    from .dedupe import dedupe
    crit, cfg = criteria.load(), lada.load_cfg()
    pool = [p for p in pool if not criteria.check(p, lada.role_of(p["category"], cfg, p["isin"]), crit)]
    kept, _ = dedupe(pool)
    return kept


def exclusion(p, cfg):
    s = cfg["support"]
    role = lada.role_of(p["category"], cfg, p["isin"])
    if p["status"] != "active":
        return f"statut {p['status']}"
    if p["auto_status"] == "introuvable":
        return "introuvable lors des dernières mises à jour"
    if p["ter"] is None:
        return "TER inconnu : impossible de comparer le coût"
    if p["aum"] is not None and p["aum"] < s["min_aum"]:
        return f"encours {p['aum'] / 1e6:.0f} M < {s['min_aum'] / 1e6:.0f} M (risque de fermeture)"
    if p["age"] is not None and p["age"] < s["min_age_years"]:
        return f"historique {p['age']:.1f} an(s) < {s['min_age_years']} ans"
    if role in s["ter_cap_roles"] and p["ter"] >= s["max_ter_core"]:
        return f"TER {p['ter']} % ≥ {s['max_ter_core']} % pour une brique"
    if role == "Or" and "PHYSICAL" not in p["name"].upper() and "PHYS" not in p["name"].upper():
        return "or non physique (ch. 69 : réplication physique exigée)"
    return ""


def _percentile_scores(group, key):
    vals = sorted(v for v in (g[key] for g in group) if v is not None)
    out = {}
    for g in group:
        v = g[key]
        if v is None or len(vals) < 2:
            out[g["isin"]] = 0.5
            continue
        if key == "aum":
            lv = [math.log(x + 1) for x in vals]
            pos = (math.log(v + 1) - lv[0]) / ((lv[-1] - lv[0]) or 1)
        else:
            pos = (v - vals[0]) / ((vals[-1] - vals[0]) or 1)
        out[g["isin"]] = 1 - pos if key in LOWER_IS_BETTER else pos
    return out


def score_group(group):
    parts = {k: _percentile_scores(group, k if k != "age" else "age") for k in WEIGHTS}
    total = sum(WEIGHTS.values())
    for g in group:
        g["score"] = round(sum(parts[k][g["isin"]] * w for k, w in WEIGHTS.items()) / total * 100, 1)
        best = max(WEIGHTS, key=lambda k: parts[k][g["isin"]] * WEIGHTS[k])
        g["why"] = {"ter": "frais les plus bas", "aum": "encours élevé", "age": "historique long",
                    "perf_3y_ann": "meilleure perf nette 3 ans", "vol_1y": "volatilité faible"}[best]
    return sorted(group, key=lambda g: (-g["score"], g["ter"] if g["ter"] is not None else 9))


def select(pool, cfg, keep=3):
    rows, excluded = [], []
    for p in pool:
        p["excluded_reason"] = exclusion(p, cfg)
        if p["excluded_reason"]:
            excluded.append(p)
    alive = [p for p in pool if not p["excluded_reason"]]
    soft = [p for p in excluded if not p["excluded_reason"].startswith(HARD)]
    for env in ("PEA", "CTO"):
        cats = sorted({p["category"] for p in alive + soft})
        for cat in cats:
            group = [dict(p) for p in alive if p["category"] == cat and (env == "CTO" or p["pea"])]
            fallback = False
            if not group:
                # Aucun ETF ne passe tous les filtres : on montre le meilleur « faute de mieux »,
                # avec le critère manqué écrit en clair, plutôt qu'une case vide.
                group = [dict(p) for p in soft if p["category"] == cat and (env == "CTO" or p["pea"])]
                fallback = True
            if not group:
                continue
            for rank, g in enumerate(score_group(group)[:keep], start=1):
                if fallback:
                    g["why"] = f"faute de mieux : {g['excluded_reason']}"
                rows.append(dict(category=cat, envelope=env, rank=rank, isin=g["isin"], name=g["name"],
                                 score=g["score"], ter=g["ter"],
                                 aum_m=round(g["aum"] / 1e6) if g["aum"] else "",
                                 age_years=round(g["age"], 1) if g["age"] is not None else "",
                                 perf_1y=g["perf_1y"], perf_3y_ann=g["perf_3y_ann"], vol_1y=g["vol_1y"],
                                 max_drawdown_5y=g["max_drawdown_5y"], source=g["source"],
                                 why=g["why"], excluded_reason=g["excluded_reason"] if fallback else ""))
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
             f"{len(winners)} gagnants ({sum(r['envelope'] == 'PEA' for r in winners)} PEA, "
             f"{sum(r['envelope'] == 'CTO' for r in winners)} compte-titres), "
             f"{len(excluded)} ETF éliminés par les filtres du ch. 69.", ""]
    if changes:
        lines += ["## Changements de n° 1 depuis la dernière fois", ""] + changes + [""]
    REPORTS.mkdir(exist_ok=True)
    (REPORTS / "selection.md").write_text("\n".join(lines), encoding="utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
