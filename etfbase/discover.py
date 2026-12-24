"""Découverte : TOUS les ETF cotés dans l'UE, depuis plusieurs sources gratuites, sans doublon.

Usage : python -m etfbase.discover [--budget N]
Sources, fusionnées par ISIN (un ETF vu partout = une seule ligne, avec la liste des sources) :
  - ESMA FIRDS : registre officiel de l'UE, toutes bourses (Paris compris), noms complets, places ;
  - Xetra : liste quotidienne de Deutsche Börse, avec les codes de cotation ;
  - SIX Swiss Exchange : ETF cotés en Suisse (hors du registre européen) ;
  - Euronext : tentée, ignorée si son export est vide.
Ensuite, gratuitement et sans appel réseau : catégorie, exclusions (levier, crypto, ETN),
parts distribuantes écartées, une seule part par fonds. Seuls les survivants sont enrichis via
Yahoo, dans la limite d'un budget d'appels par passage : les nouveaux d'abord, puis les plus anciens.
Résultat : data/candidates.csv + reports/discovery.md.
"""
import argparse
import re
import datetime as dt
import yaml
from . import CONFIG
from .isin import is_valid_isin
from .model import load_curated, load_candidates, merge_known, save_candidates
from .dedupe import fund_key, is_accumulating
from .sources import xetra, euronext, firds, six, market

# Produits à exclure d'office : levier, vente à découvert, couvertures quotidiennes.
EXCLUDE = ("LEVERAGED", " LEV ", "SHORT", " 2X", " 3X", " -1X", "DAILY", "INVERSE", " BEAR", " BULL",
           # Ni crypto, ni ETN : la liste ne garde que des ETF et des ETC.
           "BITCOIN", " BTC", "ETHEREUM", " ETH ", "SOLANA", "CRYPTO", " XRP", "CARDANO", "POLKADOT", " ETN")


ENRICH = ["aum", "history_start", "perf_1m", "perf_1y", "perf_3y_ann", "perf_5y", "perf_10y", "perf_10y_ann",
          "vol_1y", "max_drawdown_5y", "yahoo_symbol"]


from .isin import EEA
EUROPE_DOMICILES = EEA | {"CH", "GB", "JE", "GG", "XS"}   # XS, JE, GG : ETC (or, métaux) émis en Europe


def _ex(text):
    return re.sub(r"\bEX[\s-]+([A-Z&]+)", r"EX_\1", text.upper())


def _contains(up, keyword):
    """Le mot-clé figure dans le nom, mais pas juste après « ex » (« ex China » n'est pas la Chine)."""
    return re.search(r"(?<!EX_)" + re.escape(_ex(keyword)), up) is not None


def match_category(name, categories, regional=()):
    """Première catégorie dont un mot-clé figure dans le nom. Les secteurs et thèmes passent avant
    les régions : « MSCI USA Energy » est un ETF énergie, pas un ETF actions USA.
    « A+B » : tous les morceaux requis. « !MOT » : la catégorie est exclue si MOT figure dans le nom."""
    # « ex China », « ex Agriculture », « ex-USA » : ce qui suit « ex » est ce que l'ETF n'a PAS.
    # Ces mots ne doivent jamais faire entrer l'ETF dans la catégorie correspondante ; on les
    # remplace par un marqueur (« EX_CHINA ») que seule une règle écrite pour eux (EX CHINA,
    # « Actions Monde Ex USA ») reconnaît.
    up = _ex(name)
    ordered = [c for c in categories if c not in regional] + [c for c in categories if c in regional]
    for cat in ordered:
        words = [str(w) for w in categories[cat]]
        if any(w.startswith("!") and _contains(up, w[1:]) for w in words):
            continue
        if any(all(_contains(up, part) for part in w.split("+")) for w in words if not w.startswith("!")):
            return cat
    return ""


def collect(settings):
    """Interroge chaque source et fusionne par ISIN. Une source en panne n'arrête pas les autres."""
    universe, problems, counts = {}, [], {}
    sources = (
        ("FIRDS", firds.load_etfs, ()),
        ("Xetra", lambda: xetra.load_etps(settings["xetra"]), (".DE", ".F")),
        ("Euronext", euronext.load_etfs, (".PA", ".AS")),
        ("SIX", six.load_etfs, (".SW",)),
    )
    for label, loader, suffixes in sources:
        try:
            listed = loader()
        except Exception as e:
            problems.append(f"{label} indisponible : {e}")
            continue
        counts[label] = len(listed)
        for isin, x in listed.items():
            u = universe.setdefault(isin, {"name": "", "symbols": [], "sources": [], "venues": set(), "cfi": "",
                                           "currency": ""})
            if x.get("cfi"):
                u["cfi"] = x["cfi"]
            if x.get("currency") and not u["currency"]:
                u["currency"] = x["currency"]
            u["sources"].append(label)
            # Le nom complet de FIRDS est préféré aux abréviations des bourses.
            if x.get("name") and (label == "FIRDS" or not u["name"]):
                u["name"] = x["name"]
            u["venues"] |= set(x.get("venues") or ())
            if label == "Xetra":
                u["venues"].add("XETR")
            if x.get("mnemonic"):
                u["symbols"] += [x["mnemonic"] + sfx for sfx in suffixes]
    return universe, problems, counts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--no-market", action="store_true", help="ne pas enrichir les candidats via Yahoo")
    ap.add_argument("--budget", type=int, default=None,
                    help="nombre maximal d'ETF enrichis via Yahoo pendant ce passage")
    ap.add_argument("--new-only", action="store_true", help="(compatibilité) équivaut au budget quotidien")
    args = ap.parse_args()
    settings = yaml.safe_load((CONFIG / "settings.yml").read_text(encoding="utf-8"))
    budget = args.budget if args.budget is not None else settings["market"].get("daily_budget", 250)
    cats = yaml.safe_load((CONFIG / "categories.yml").read_text(encoding="utf-8"))["categories"]
    known = {r["isin"] for r in load_curated()}
    regional = set(yaml.safe_load((CONFIG / "selection.yml").read_text(encoding="utf-8"))["regional"])
    previous = {r["isin"]: r for r in load_candidates(recategorize=False)}
    today = dt.date.today().isoformat()

    universe, problems, counts = collect(settings)
    for label, n in counts.items():
        print(f"{label} : {n} ETF/ETP")
    if not universe:
        raise SystemExit("Aucune source disponible : candidats inchangés. " + " | ".join(problems))

    # Places de cotation des ETF de ta base, pour le tableau.
    import json
    from . import DATA
    base_venues = {i: {"venues": firds.venue_labels(universe[i]["venues"]), "sources": "+".join(universe[i]["sources"]),
                       "cfi": universe[i]["cfi"], "currency": universe[i]["currency"],
                       "official_name": universe[i]["name"]}
                   for i in known if i in universe}
    (DATA / "base_venues.json").write_text(json.dumps(base_venues, ensure_ascii=False), encoding="utf-8")

    # 1) Tri gratuit, sans appel réseau.
    kept, stats = {}, {"univers": len(universe), "hors catégorie": 0, "exclus (levier, crypto, ETN)": 0,
                       "distribuants": 0, "réservés aux professionnels": 0, "domiciliés hors d'Europe": 0,
                       "autre part du même fonds": 0, "déjà dans ta base": 0}
    for isin, x in universe.items():
        if not is_valid_isin(isin):
            continue
        if isin in known:
            stats["déjà dans ta base"] += 1
            continue
        # Fonds américains (US…), canadiens, japonais… cotés en Allemagne ou en Suisse : jamais
        # UCITS, donc jamais affichés. On les écarte AVANT Yahoo : ils remplissaient la file
        # d'attente, n'ont aucune cotation européenne, et faisaient sauter le coupe-circuit à tort.
        if isin[:2] not in EUROPE_DOMICILES:
            stats["domiciliés hors d'Europe"] += 1
            continue
        name = x["name"] or previous.get(isin, {}).get("name", "")
        if any(w in f" {name.upper()} " for w in EXCLUDE):
            stats["exclus (levier, crypto, ETN)"] += 1
            continue
        cat = match_category(name, cats, regional)
        if not cat:
            stats["hors catégorie"] += 1
            continue
        official = firds.cfi_distribution(x["cfi"])
        if official == "distribuant" or (official is None and is_accumulating(name) is False):
            stats["distribuants"] += 1
            continue
        if firds.cfi_professional_only(x["cfi"]):
            stats["réservés aux professionnels"] += 1
            continue
        key = (fund_key(name) or isin, cat)
        cand = dict(isin=isin, name=name, category=cat, x=x)
        best = kept.get(key)
        # Une part par fonds : on garde celle qui a un code de cotation Xetra (plus facile à suivre),
        # sinon la première vue. La part écartée reste listée dans le rapport.
        if best is None or (not best["x"]["symbols"] and x["symbols"]):
            if best is not None:
                stats["autre part du même fonds"] += 1
            kept[key] = cand
        else:
            stats["autre part du même fonds"] += 1

    # 2) Enrichissement Yahoo, dans la limite du budget : nouveaux d'abord, puis les plus anciens.
    def age(c):
        old = previous.get(c["isin"], {})
        return (1 if old.get("enriched_on") else 0, old.get("enriched_on") or "")
    queue = sorted(kept.values(), key=age)
    to_enrich = {c["isin"] for c in queue[:budget]} if not args.no_market else set()

    import time
    out, enriched_ok, enriched_fail, no_listing, streak, breaker = [], 0, 0, 0, 0, False
    for c in queue:
        isin, x, old = c["isin"], c["x"], previous.get(c["isin"], {})
        row = {k: v for k, v in old.items() if v != ""}
        row.update(isin=isin, name=old.get("name") if old.get("enriched_on") and old.get("name") else c["name"],
                   mnemonic=(x["symbols"][0].split(".")[0] if x["symbols"] else old.get("mnemonic", "")),
                   suggested_category=c["category"], found_on=old.get("found_on", today),
                   sources="+".join(x["sources"]), venues=firds.venue_labels(x["venues"]), cfi=x["cfi"],
                   currency=x["currency"] or old.get("currency", ""),
                   official_name=x["name"] or old.get("official_name", ""))
        if isin in to_enrich and breaker:
            pass   # coupe-circuit déclenché : on garde les données connues, nouvel essai au prochain passage
        elif isin in to_enrich:
            time.sleep(0.4)   # rythme poli : Yahoo bloque les rafales
            symbols = market.european(list(dict.fromkeys(x["symbols"]))) or market.resolve_symbols(isin)
            if not symbols:
                # Yahoo ne connaît aucune cotation européenne de cet ETF : ce n'est pas une panne.
                row["enriched_on"] = today
                no_listing += 1
                out.append(row)
                continue
            mk = market.fetch(symbols, settings["market"]["history_period"])
            mk.pop("_closes", None)
            if mk:
                row = merge_known(row, {k: mk.get(k, "") for k in ENRICH})
                row["ter"] = mk.get("ter_yahoo", "") or old.get("ter", "")
                if mk.get("long_name"):
                    row["name"] = mk["long_name"]
                row["enriched_on"] = today
                enriched_ok += 1
                streak = 0
            else:
                # Yahoo n'a rien rendu (limite d'appels, panne, ETF inconnu) : on GARDE les données
                # déjà connues. Une réponse ratée ne doit jamais effacer une donnée valide.
                # On note la date de l'essai pour passer aux autres ETF au prochain passage.
                row["enriched_on"] = today
                enriched_fail += 1
                streak += 1
                if streak >= 25:
                    breaker = True
                    problems.append("Yahoo : 25 échecs d'affilée, enrichissement arrêté pour ce passage "
                                    "(limite d'appels probable) ; données déjà connues conservées")
        out.append(row)
    print("Tri :", " | ".join(f"{k} {v}" for k, v in stats.items()))
    print(f"Yahoo : {enriched_ok} réussis, {enriched_fail} sans réponse (données conservées), "
          f"{no_listing} sans cotation européenne connue, "
          f"sur {len(to_enrich)} prévus (budget {budget}), "
          f"{sum(1 for r in out if not r.get('enriched_on'))} en attente")
    for p in problems:
        print("INCIDENT", p)
    save_candidates(out)
    fresh = [c for c in out if c["found_on"] == today and c["isin"] not in previous]
    gone = [c for i, c in previous.items() if i not in {o["isin"] for o in out}]
    print(f"{len(out)} candidats, dont {len(fresh)} nouveaux aujourd'hui et {len(gone)} disparus de la cote")
    from . import REPORTS
    REPORTS.mkdir(exist_ok=True)
    lines = [f"# Découverte du {today}", "",
             "Sources : " + ", ".join(f"{k} {v}" for k, v in counts.items()) + (" ; incidents : " + " | ".join(problems) if problems else ""),
             "", "Tri : " + " ; ".join(f"{k} {v}" for k, v in stats.items()), "",
             f"{len(out)} ETF découverts suivis ; Yahoo : {enriched_ok} réussis, {enriched_fail} sans réponse (données conservées), {no_listing} sans cotation européenne connue, sur {len(to_enrich)} prévus, "
             f"{sum(1 for r in out if not r.get('enriched_on'))} en attente de données.", ""]
    if fresh:
        lines += ["## Nouveaux ETF", ""] + [f"- `{c['isin']}` {c['name']} → {c['suggested_category']}" for c in fresh] + [""]
    if gone:
        lines += ["## Retirés (plus cotés nulle part dans l'UE ni en Suisse)", ""] + [f"- `{c['isin']}` {c['name']}" for c in gone] + [""]
    (REPORTS / "discovery.md").write_text("\n".join(lines), encoding="utf-8")


if __name__ == "__main__":
    main()
