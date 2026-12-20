"""Construit le site GitHub Pages : docs/data.json + docs/index.html (tableau filtrable).

Usage : python -m etfbase.site
"""
import json
import datetime as dt
from . import DOCS, ROOT
from .isin import domicile
from .model import load_curated, load_metrics

NUM = ["ter", "last_price", "aum", "perf_1y", "perf_3y_ann", "perf_5y_ann", "vol_1y",
       "max_drawdown_5y", "corr_world_1y", "corr_portfolio_1y", "avg_volume_3m"]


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
    payload = {"generated": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d %H:%M UTC"), "rows": build_rows()}
    (DOCS / "data.json").write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    html = (ROOT / "etfbase" / "template.html").read_text(encoding="utf-8")
    (DOCS / "index.html").write_text(html, encoding="utf-8")
    print(f"docs/ généré : {len(payload['rows'])} lignes")


if __name__ == "__main__":
    main()
