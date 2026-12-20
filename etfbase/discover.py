"""Découverte : ETF cotés sur Xetra, absents de la base, qui correspondent à une catégorie.

Usage : python -m etfbase.discover
Résultat : data/candidates.csv. Rien n'entre dans la base sans ton choix : tu copies
la ligne voulue dans data/etfs.csv. La curation, c'est la valeur du projet.
"""
import argparse
import datetime as dt
import yaml
from . import CONFIG
from .isin import is_valid_isin
from .model import load_curated, load_candidates, save_candidates
from .sources import xetra, euronext, market

# Produits à exclure d'office : levier, vente à découvert, couvertures quotidiennes.
EXCLUDE = ("LEVERAGED", " LEV ", "SHORT", " 2X", " 3X", " -1X", "DAILY", "INVERSE", " BEAR", " BULL",
           # Ni crypto, ni ETN : la liste ne garde que des ETF et des ETC.
           "BITCOIN", " BTC", "ETHEREUM", " ETH ", "SOLANA", "CRYPTO", " XRP", "CARDANO", "POLKADOT", " ETN")


ENRICH = ["aum", "history_start", "perf_1m", "perf_1y", "perf_3y_ann", "perf_5y", "perf_10y", "perf_10y_ann",
          "vol_1y", "max_drawdown_5y", "yahoo_symbol"]


def match_category(name, categories, regional=()):
    """Première catégorie dont un mot-clé figure dans le nom. Les secteurs et thèmes passent avant
    les régions : « MSCI USA Energy » est un ETF énergie, pas un ETF actions USA.
    « A+B » : tous les morceaux requis. « !MOT » : la catégorie est exclue si MOT figure dans le nom."""
    up = name.upper()
    ordered = [c for c in categories if c not in regional] + [c for c in categories if c in regional]
    for cat in ordered:
        words = [str(w) for w in categories[cat]]
        if any(w.startswith("!") and w[1:].upper() in up for w in words):
            continue
        if any(all(part.upper() in up for part in w.split("+")) for w in words if not w.startswith("!")):
            return cat
    return ""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--no-market", action="store_true", help="ne pas enrichir les candidats via Yahoo")
    ap.add_argument("--new-only", action="store_true",
                    help="passage quotidien : n'interroger Yahoo que pour les ETF jamais vus ; "
                         "les autres gardent leurs données de la dernière mise à jour complète")
    args = ap.parse_args()
    settings = yaml.safe_load((CONFIG / "settings.yml").read_text(encoding="utf-8"))
    cats = yaml.safe_load((CONFIG / "categories.yml").read_text(encoding="utf-8"))["categories"]
    known = {r["isin"] for r in load_curated()}
    regional = set(yaml.safe_load((CONFIG / "selection.yml").read_text(encoding="utf-8"))["regional"])
    previous = {r["isin"]: r for r in load_candidates()}
    today = dt.date.today().isoformat()
    # Plusieurs sources, fusionnées par ISIN : un ETF vu sur Xetra ET sur Euronext = une seule ligne.
    universe, problems = {}, []
    for label, loader, suffixes in (
        ("Xetra", lambda: xetra.load_etps(settings["xetra"]), (".DE", ".F")),
        ("Euronext", euronext.load_etfs, (".PA", ".AS")),
    ):
        try:
            listed = loader()
        except Exception as e:
            problems.append(f"{label} indisponible : {e}")
            continue
        for isin, x in listed.items():
            u = universe.setdefault(isin, {"name": x["name"], "symbols": [], "sources": []})
            u["sources"].append(label)
            if x.get("mnemonic"):
                u["symbols"] += [x["mnemonic"] + sfx for sfx in suffixes]
        print(f"{label} : {len(listed)} ETF/ETP")
    if not universe:
        raise SystemExit("Aucune source disponible : candidats inchangés. " + " | ".join(problems))

    out = []
    for isin, x in universe.items():
        if isin in known or not is_valid_isin(isin):
            continue
        if any(w in f" {x['name'].upper()} " for w in EXCLUDE):
            continue
        cat = match_category(x["name"], cats, regional)
        if not cat:
            continue
        found_on = previous.get(isin, {}).get("found_on", today)
        row = dict(isin=isin, name=x["name"], mnemonic=(x["symbols"][0].split(".")[0] if x["symbols"] else ""),
                   suggested_category=cat, found_on=found_on, sources="+".join(x["sources"]))
        old = previous.get(isin)
        if args.new_only and old:
            # Déjà connu : on garde ses données (nom complet, perf, encours) sans rappeler Yahoo.
            row.update({k: v for k, v in old.items() if k not in ("suggested_category", "sources") and v != ""})
            row["suggested_category"] = cat
            out.append(row)
            continue
        if not args.no_market and x["symbols"]:
            mk = market.fetch(list(dict.fromkeys(x["symbols"])), settings["market"]["history_period"])
            mk.pop("_closes", None)
            row.update({k: mk.get(k, "") for k in ENRICH})
            row["ter"] = mk.get("ter_yahoo", "")
            if mk.get("long_name"):
                row["name"] = mk["long_name"]   # nom complet Yahoo plutôt que l'abréviation de la bourse
        out.append(row)
    for p in problems:
        print("INCIDENT", p)
    save_candidates(out)
    fresh = [c for c in out if c["found_on"] == today and c["isin"] not in previous]
    gone = [c for i, c in previous.items() if i not in {o["isin"] for o in out}]
    print(f"{len(out)} candidats, dont {len(fresh)} nouveaux aujourd'hui et {len(gone)} disparus de la cote")
    from . import REPORTS
    REPORTS.mkdir(exist_ok=True)
    lines = [f"# Découverte du {today}", "", f"{len(out)} ETF découverts suivis.", ""]
    if fresh:
        lines += ["## Nouveaux ETF", ""] + [f"- `{c['isin']}` {c['name']} → {c['suggested_category']}" for c in fresh] + [""]
    if gone:
        lines += ["## Retirés (plus cotés sur Xetra)", ""] + [f"- `{c['isin']}` {c['name']}" for c in gone] + [""]
    (REPORTS / "discovery.md").write_text("\n".join(lines), encoding="utf-8")


if __name__ == "__main__":
    main()
