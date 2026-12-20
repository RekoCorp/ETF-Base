"""Construit le site GitHub Pages : docs/data.json + docs/index.html (tableau filtrable).

Usage : python -m etfbase.site
"""
import json
import datetime as dt
from . import DOCS, ROOT
from .isin import domicile
from . import CONFIG, DATA
import yaml
from . import lada
from .model import load_curated, load_metrics

NUM = ["ter", "last_price", "aum", "perf_1y", "perf_3y_ann", "perf_5y_ann", "vol_1y",
       "max_drawdown_5y", "ma7y_gap_pct", "corr_world_1y", "corr_portfolio_1y", "avg_volume_3m"]


LCFG = lada.load_cfg()


def _json(path, default):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (FileNotFoundError, ValueError):
        return default


def build_selection():
    import csv
    path = DATA / "selection.csv"
    if not path.exists():
        return []
    with open(path, newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    for r in rows:
        r["role"] = lada.role_of(r["category"], LCFG, r["isin"])
    return rows


def build_dashboard():
    pf = yaml.safe_load((CONFIG / "portfolio.yml").read_text(encoding="utf-8")) or {}
    return lada.dashboard(pf.get("positions") or [], LCFG, _json(DATA / "portfolio_corr.json", []))


def build_rows():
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
        row["role"] = lada.role_of(r["category"], LCFG, r["isin"])
        p, n, fails, unknown = lada.support_checks(r, metrics.get(r["isin"], {}), LCFG)
        row["ch69"] = f"{p}/{n}" if n else "—"
        row["ch69_ok"] = n > 0 and p == n
        row["ch69_notes"] = "; ".join(fails + [f"{u} inconnu(e)" for u in unknown])
        rows.append(row)
    # Meilleur TER par catégorie, parmi les ETF achetables
    best = {}
    for row in rows:
        if row["status"] == "active" and row["ter"] is not None:
            c = row["category"]
            best[c] = min(best.get(c, 99), row["ter"])
    for row in rows:
        row["best_ter"] = row["status"] == "active" and row["ter"] == best.get(row["category"])
    return rows


def main():
    DOCS.mkdir(exist_ok=True)
    payload = {"generated": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
               "rows": build_rows(), "regime": _json(DATA / "regime.json", None),
               "dashboard": build_dashboard(), "selection": build_selection()}
    (DOCS / "data.json").write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    html = (ROOT / "etfbase" / "template.html").read_text(encoding="utf-8")
    (DOCS / "index.html").write_text(html, encoding="utf-8")
    import shutil
    for f in (ROOT / "etfbase" / "static").iterdir():   # manifeste, service worker, icônes
        shutil.copy(f, DOCS / f.name)
    print(f"docs/ généré : {len(payload['rows'])} lignes")


if __name__ == "__main__":
    main()
