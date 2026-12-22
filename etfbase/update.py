"""Mise à jour automatique de data/metrics.csv + rapport des changements.

Usage : python -m etfbase.update [--no-market]
Chaque source est isolée : si l'une tombe, les autres continuent et le rapport le dit.
"""
import argparse
import datetime as dt
import yaml
from . import CONFIG, REPORTS
from .model import load_curated, load_metrics, save_metrics
import json
from . import DATA
from . import lada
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

    bench = None if args.no_market else market.history(cfg["market"]["benchmark"], "2y")
    if bench is None and not args.no_market:
        problems.append(f"Indice de référence {cfg['market']['benchmark']} indisponible : pas de corrélation")

    positions = (yaml.safe_load((CONFIG / "portfolio.yml").read_text(encoding="utf-8")) or {}).get("positions") or []
    port = market.portfolio_closes(positions, "2y") if positions and not args.no_market else None
    if positions and port is None and not args.no_market:
        problems.append("Portefeuille : une position est introuvable sur Yahoo, corrélation non calculée")

    lcfg = lada.load_cfg()
    reg = None
    if not args.no_market:
        from . import fx
        try:
            fx.refresh(market.history)
        except Exception as e:
            problems.append(f"Taux de change non rafraîchis (repli sur des taux fixes) : {e}")
    if not args.no_market:
        try:
            reg = lada.compute_regime(lcfg)
        except Exception as e:
            reg = None
            problems.append(f"Régime (ch. 45) non calculé : {e}")
        if reg:
            (DATA / "regime.json").write_text(json.dumps(reg, ensure_ascii=False, indent=1), encoding="utf-8")
        pairs = []
        hist = {p["name"]: market.history(p["symbol"], "2y") for p in positions if p.get("symbol")}
        names = [n for n, h in hist.items() if h is not None]
        for i, a in enumerate(names):
            for b in names[i + 1:]:
                c = market.correlation(hist[a], hist[b])
                if c != "":
                    pairs.append([a, b, c])
        (DATA / "portfolio_corr.json").write_text(json.dumps(pairs, ensure_ascii=False), encoding="utf-8")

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
                closes = mk.pop("_closes", None)
                m.update(mk)
                m["corr_world_1y"] = market.correlation(closes, bench)
                m["corr_portfolio_1y"] = market.correlation(closes, port)
                # Ch. 68 : règle de sortie, poche cyclique UNIQUEMENT (le périmètre fait partie de la règle)
                if lada.role_of(r["category"], lcfg, isin) == "Cyclique":
                    full = market.history(m["yahoo_symbol"], "max")
                    sig = lada.ma_signal(full, lcfg["ma_sessions"], lcfg["neutral_zone_pct"]) if full is not None else None
                    m["ma7y_state"] = sig["state"] if sig else "historique < 7 ans"
                    m["ma7y_gap_pct"] = sig["gap_pct"] if sig else ""
            else:
                problems.append(f"Pas de cours Yahoo pour {isin} {r['name']}")
        m["updated_at"] = today
        new[isin] = m

    save_metrics(new)
    write_report(today, curated, newly_missing, recovered, problems, reg)


def write_report(today, curated, newly_missing, recovered, problems, reg=None):
    REPORTS.mkdir(exist_ok=True)
    lines = [f"# Mise à jour du {today}", "", f"{len(curated)} ETF suivis.", ""]
    if reg:
        g, i = reg["growth"], reg["inflation"]
        lines += [f"## Régime de marché (LA LADA, ch. 45) : quadrant {reg['quadrant']}, {reg['name']}", "",
                  f"- Croissance (actions / pétrole) : {g['state']} de la moyenne 7 ans ({g['gap_pct']:+} %)",
                  f"- Inflation (or / obligations longues) : {i['state']} de la moyenne 7 ans ({i['gap_pct']:+} %)",
                  f"- {reg['tilt']}", "",
                  "_À lire une fois par trimestre, pas entre deux revues (ch. 45, test de violation)._", ""]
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
