"""Construit le site GitHub Pages et la liste GitHub.

Usage : python -m etfbase.site

Produit docs/data.json, docs/index.html (+ manifeste, icônes, service worker), docs/nouveautes.xml
(flux RSS), data/winners_history.json, LISTE.md et la liste dans README.md.
Les lignes viennent de pool.build() et les gagnants de select : exactement les mêmes règles que
`python -m etfbase.select`.
"""
import datetime as dt
import json
import shutil
from zoneinfo import ZoneInfo

from . import DOCS, ROOT, criteria, feed, liste, pool, select


# Seuls ces champs partent dans docs/data.json (téléchargé par chaque visiteur) : ce que le
# tableau affiche, filtre ou exporte. Le reste reste dans data/ pour le robot.
PUBLIC = ("isin", "name", "ticker", "category", "issuer", "asset_type", "currency", "pea", "replication",
          "hedging", "ter", "best_ter", "aum_eur", "aum_source", "picks", "is_new", "found_on", "source",
          "other_classes", "issuer_url", "issuer_direct", "justetf_url")


def criteria_text():
    """Les critères permanents en clair, affichés sous le titre du site."""
    c = criteria.load()
    bricks = " et ".join(k[0].lower() + k[1:] for k in (c.get("replication_physique_pour") or {})) or "aucune brique"
    return {"date": str(c.get("date", "")), "items": [
        ["Structure", "UCITS + ETC physiques"], ["Type", "ETF et ETC, sans crypto ni ETN"],
        ["Distribution", "capitalisant confirmé"], ["Réplication physique", bricks],
        ["Change", "couvert ou non (colonne Change)"],
        ["Achetable en France", "ouvert aux particuliers, coté en France ou sur une plateforme européenne ou suisse"],
        ["Encours", f"≥ {(c.get('encours_min_eur') or 0) / 1e6:.0f} M€, réexaminé à chaque mise à jour"]]}


def mark_winners(rows):
    """Ajoute `picks` (« CTO#1 », « PEA#2 »…) à chaque ligne, d'après la sélection."""
    sel, _ = select.select(select.candidates(rows))
    picks = {}
    for s in sel:
        picks.setdefault(s["isin"], []).append(f"{s['envelope']}#{s['rank']}")
    cheapest = {}
    for r in rows:
        r["picks"] = sorted(picks.get(r["isin"], []))
        if r.get("ter") is not None:
            cheapest[r["category"]] = min(cheapest.get(r["category"], 99), r["ter"])
    for r in rows:   # frais en vert : le moins cher de sa catégorie
        r["best_ter"] = r.get("ter") is not None and r["ter"] == cheapest.get(r["category"])
    return sel


def build_stats(rows, shown):
    founds = sorted(r["found_on"] for r in rows if r.get("found_on"))
    baseline = founds[0] if founds else ""
    month_ago = (dt.date.today() - dt.timedelta(days=30)).isoformat()
    # « Ajoutés » = apparus après l'inventaire initial, au cours des 30 derniers jours.
    added = [r for r in shown if r.get("found_on") and r["found_on"] > baseline and r["found_on"] >= month_ago]
    return {"updated": dt.datetime.now(ZoneInfo("Europe/Paris")).strftime("%d/%m/%Y à %H:%M"),
            "added_30d": len(added), "shown": len(shown), "total": len(rows), "baseline": baseline,
            "hidden_aum": sum(1 for r in rows if any(g.startswith("encours") for g in r["gate"]))}


def main():
    DOCS.mkdir(exist_ok=True)
    rows = pool.build()
    shown = [r for r in rows if not r["gate"] and r.get("status") == "active"]
    mark_winners(shown)
    stats = build_stats(rows, shown)
    now = dt.datetime.now(dt.timezone.utc)
    payload = {"generated": now.strftime("%Y-%m-%d %H:%M UTC"), "generated_iso": now.isoformat(timespec="seconds"),
               "stats": stats, "criteria": criteria_text(),
               "rows": [{k: r.get(k) for k in PUBLIC} for r in shown]}
    (DOCS / "data.json").write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    shutil.copy(ROOT / "etfbase" / "template.html", DOCS / "index.html")
    for f in (ROOT / "etfbase" / "static").iterdir():   # manifeste, service worker, icônes
        shutil.copy(f, DOCS / f.name)
    hist = feed.record(shown)
    (DOCS / "nouveautes.xml").write_text(feed.rss(shown, hist), encoding="utf-8")
    n = liste.write(shown, stats, feed.changes(hist, days=7))
    print(f"docs/ généré : {len(shown)} ETF affichés sur {len(rows)} ; LISTE.md et README : {n} gagnants")


if __name__ == "__main__":
    main()
