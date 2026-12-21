"""Lecture/écriture des deux tables.

- data/etfs.csv    : table CURÉE, éditée par un humain (toi). Le robot ne la modifie jamais.
- data/metrics.csv : table AUTOMATIQUE, réécrite à chaque mise à jour.
Séparer les deux évite tout conflit entre ton jugement et le robot.
"""
import csv
from . import DATA

CURATED_FIELDS = ["isin", "name", "category", "asset_type", "issuer", "ticker", "fund_currency",
                  "pea", "region", "ter", "aum_manual_eur", "aum_manual_date", "distribution", "replication", "liquidity_manual", "status", "comment", "reviewed_on"]

METRIC_FIELDS = ["isin", "figi_found", "figi_name", "listings", "xetra_listed", "xetra_mnemonic",
                 "yahoo_symbol", "quote_currency", "last_price", "aum", "perf_1y", "perf_3y_ann",
                 "perf_5y_ann", "perf_1m", "perf_5y", "perf_10y", "perf_10y_ann", "vol_1y", "max_drawdown_5y", "corr_world_1y", "corr_portfolio_1y", "avg_volume_3m", "history_start", "ma7y_state", "ma7y_gap_pct", "first_seen",
                 "last_seen", "missing_runs", "auto_status", "updated_at"]

STATUSES = {"active", "watch", "closed", "not_eu_retail"}


def _read(path):
    if not path.exists():
        return []
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def _write(path, rows, fields):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
        w.writeheader()
        for r in sorted(rows, key=lambda r: (r.get("category", ""), r["isin"])):
            w.writerow(r)


def load_curated():
    return _read(DATA / "etfs.csv")


def load_metrics():
    return {r["isin"]: r for r in _read(DATA / "metrics.csv")}


def save_metrics(metrics: dict):
    _write(DATA / "metrics.csv", metrics.values(), METRIC_FIELDS)


def load_candidates():
    return _read(DATA / "candidates.csv")


def save_candidates(rows):
    _write(DATA / "candidates.csv", rows, ["isin", "name", "mnemonic", "suggested_category", "found_on", "sources",
                                          "venues", "cfi", "currency", "enriched_on",
                                          "ter", "aum", "history_start", "perf_1m", "perf_1y", "perf_3y_ann",
                                          "perf_5y", "perf_10y", "perf_10y_ann",
                                          "vol_1y", "max_drawdown_5y", "yahoo_symbol"])
