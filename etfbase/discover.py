"""Découverte : ETF cotés sur Xetra, absents de la base, qui correspondent à une catégorie.

Usage : python -m etfbase.discover
Résultat : data/candidates.csv. Rien n'entre dans la base sans ton choix : tu copies
la ligne voulue dans data/etfs.csv. La curation, c'est la valeur du projet.
"""
import datetime as dt
import yaml
from . import CONFIG
from .model import load_curated, load_candidates, save_candidates
from .sources import xetra


def match_category(name, categories):
    up = name.upper()
    for cat, words in categories.items():
        if any(w.upper() in up for w in words):
            return cat
    return ""


def main():
    settings = yaml.safe_load((CONFIG / "settings.yml").read_text(encoding="utf-8"))
    cats = yaml.safe_load((CONFIG / "categories.yml").read_text(encoding="utf-8"))["categories"]
    known = {r["isin"] for r in load_curated()}
    previous = {r["isin"]: r for r in load_candidates()}
    today = dt.date.today().isoformat()
    out = []
    for isin, x in xetra.load_etps(settings["xetra"]).items():
        if isin in known:
            continue
        cat = match_category(x["name"], cats)
        if not cat:
            continue
        found_on = previous.get(isin, {}).get("found_on", today)
        out.append(dict(isin=isin, name=x["name"], mnemonic=x["mnemonic"],
                        suggested_category=cat, found_on=found_on))
    save_candidates(out)
    fresh = [c for c in out if c["found_on"] == today and c["isin"] not in previous]
    print(f"{len(out)} candidats, dont {len(fresh)} nouveaux aujourd'hui")


if __name__ == "__main__":
    main()
