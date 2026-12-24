"""Mise à jour automatique de data/metrics.csv + rapport des changements.

Usage : python -m etfbase.update [--no-market]
Chaque source est isolée : si l'une tombe, les autres continuent et le rapport le dit.
"""
import argparse
import datetime as dt
import yaml
from . import CONFIG, REPORTS
from .model import load_curated, load_metrics, merge_known, save_metrics
from .sources import openfigi, xetra, market


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--no-market", action="store_true", help="sauter yfinance (plus rapide)")
    args = ap.parse_args()

    cfg = yaml.safe_load((CONFIG / "settings.yml").read_text(encoding="utf-8"))
    today = dt.date.today().isoformat()
    curated = load_curated()
    old = load_metrics()
    isins = [r["isin"] for r in curated]
    problems = []

    try:
        figi = openfigi.map_isins(isins, cfg["openfigi"])
    except Exception as e:
        figi = None
        problems.append(f"OpenFIGI indisponible : {e}")
    try:
        xet = xetra.load_etps(cfg["xetra"])
    except Exception as e:
        xet = None
        problems.append(f"Xetra indisponible : {e}")

    if not args.no_market:
        from . import fx
        try:
            fx.refresh(market.history)
        except Exception as e:
            problems.append(f"Taux de change non rafraîchis (repli sur des taux fixes) : {e}")

    threshold = cfg["lifecycle"]["missing_runs_before_flag"]
    new, newly_missing, recovered = {}, [], []
    for r in curated:
        isin = r["isin"]
        m = dict(old.get(isin, {}), isin=isin)
        m.setdefault("first_seen", today)
        f = figi.get(isin) if figi else None
        x = xet.get(isin) if xet else None
        if f is not None:
            m.update(figi_found=f["found"], figi_name=f["name"], listings=" ".join(f["listings"]))
        if xet is not None:
            m.update(xetra_listed=bool(x), xetra_mnemonic=x["mnemonic"] if x else "")

        # Cycle de vie : on ne compte une absence que si les deux sources ont répondu.
        if figi is not None and xet is not None:
            seen = (f and f["found"]) or bool(x)
            prev = int(m.get("missing_runs") or 0)
            if seen:
                if m.get("auto_status") == "introuvable":
                    recovered.append(r)
                m.update(last_seen=today, missing_runs=0, auto_status="ok")
            else:
                m["missing_runs"] = prev + 1
                if m["missing_runs"] >= threshold and m.get("auto_status") != "introuvable":
                    m["auto_status"] = "introuvable"
                    newly_missing.append(r)
                elif m["missing_runs"] < threshold:
                    m["auto_status"] = "à surveiller"

        if not args.no_market and r["status"] != "not_eu_retail":
            mnemo = m.get("xetra_mnemonic") or ""
            bases = [b for b in dict.fromkeys([mnemo, r["ticker"]]) if b]
            candidates = [b + s for b in bases for s in cfg["market"]["yahoo_suffixes"]]
            mk = market.fetch(candidates, cfg["market"]["history_period"])
            if not mk:   # aucun ticker connu ne marche : on cherche les cotations européennes par ISIN
                mk = market.fetch(market.resolve_symbols(r["isin"]), cfg["market"]["history_period"])
            if mk:
                mk.pop("_closes", None)
                m = merge_known(m, mk)
            else:
                problems.append(f"Pas de cours Yahoo pour {isin} {r['name']}")
        m["updated_at"] = today
        new[isin] = m

    save_metrics(new)
    write_report(today, curated, newly_missing, recovered, problems)


def write_report(today, curated, newly_missing, recovered, problems):
    REPORTS.mkdir(exist_ok=True)
    lines = [f"# Mise à jour du {today}", "", f"{len(curated)} ETF suivis.", ""]
    if newly_missing:
        lines += ["## ⚠️ Introuvables (décision requise)", "",
                  "Absents d'OpenFIGI et de Xetra plusieurs fois de suite. Vérifie chez l'émetteur "
                  "(fermeture, fusion, changement d'ISIN) puis passe `status` à `closed` dans "
                  "`data/etfs.csv` si c'est confirmé.", ""]
        lines += [f"- `{r['isin']}` {r['name']}" for r in newly_missing] + [""]
    if recovered:
        lines += ["## ✅ Retrouvés", ""] + [f"- `{r['isin']}` {r['name']}" for r in recovered] + [""]
    if problems:
        lines += ["## Incidents de collecte", ""] + [f"- {p}" for p in problems] + [""]
    (REPORTS / "last_update.md").write_text("\n".join(lines), encoding="utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
