"""Lecture et écriture des fichiers de data/ (base curée, métriques, ETF découverts).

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
                 "perf_5y_ann", "perf_1m", "perf_5y", "perf_10y", "perf_10y_ann", "vol_1y", "max_drawdown_5y", "avg_volume_3m", "history_start", "first_seen",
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


MARKET_FIELDS = ("aum", "last_price", "perf_1m", "perf_1y", "perf_3y_ann", "perf_5y", "perf_5y_ann", "perf_10y",
                 "perf_10y_ann", "vol_1y", "max_drawdown_5y",
                 "avg_volume_3m", "history_start", "quote_currency", "ter_yahoo", "long_name")


def _drop_us_twin(r):
    """Données Yahoo venues d'une cotation américaine (symbole sans suffixe de bourse) : c'est le
    jumeau américain du fonds UCITS, ses chiffres sont faux pour nous. On les traite comme inconnus."""
    sym = r.get("yahoo_symbol") or ""
    if sym and "." not in sym:
        for k in MARKET_FIELDS:
            if k in r:
                r[k] = ""
        r["yahoo_symbol"] = ""
    return r


def merge_known(old, fresh):
    """Fusionne une réponse de source dans les données connues, champ par champ : une valeur
    vide (Yahoo omet parfois l'encours ou les frais d'un passage à l'autre) ne remplace JAMAIS
    une valeur déjà connue. Une valeur nouvelle non vide remplace l'ancienne."""
    out = dict(old)
    for k, v in fresh.items():
        if v not in ("", None) or k not in out:
            out[k] = v
    return out


def load_metrics():
    return {r["isin"]: _drop_us_twin(r) for r in _read(DATA / "metrics.csv")}


def save_metrics(metrics: dict):
    _write(DATA / "metrics.csv", metrics.values(), METRIC_FIELDS)


def load_candidates(recategorize=True):
    """Candidats découverts. Si le nom d'un candidat tombe sous une exclusion (« !MOT ») de sa
    catégorie dans les règles ACTUELLES de config/categories.yml, il est reclassé tout de suite,
    sans attendre la prochaine découverte (ex. un ETF « ex China » sort d'« Actions Chine »)."""
    rows = [_drop_us_twin(r) for r in _read(DATA / "candidates.csv")]
    if recategorize and rows:
        import yaml
        from . import CONFIG
        from .discover import match_category
        cats = yaml.safe_load((CONFIG / "categories.yml").read_text(encoding="utf-8"))["categories"]
        regional = set(yaml.safe_load((CONFIG / "selection.yml").read_text(encoding="utf-8"))["regional"])
        from .discover import _contains, _ex
        for r in rows:
            up = _ex(r.get("name", ""))
            words = [str(w) for w in cats.get(r.get("suggested_category"), [])]
            banned = any(w.startswith("!") and _contains(up, w[1:]) for w in words)
            # « ex China » rangé en « Actions Chine » : le mot-clé n'apparaît QUE derrière « ex ».
            only_after_ex = any(f"EX_{_ex(w)}" in up or f"EX_{_ex(w).split()[0]}" in up
                                for w in words if not w.startswith("!") and "+" not in w) and not any(
                _contains(up, w) for w in words if not w.startswith("!") and "+" not in w)
            if banned or only_after_ex:
                r["suggested_category"] = match_category(r.get("name", ""), cats, regional) or ""
    return rows


def save_candidates(rows):
    _write(DATA / "candidates.csv", rows, ["isin", "name", "mnemonic", "suggested_category", "found_on", "sources",
                                          "venues", "cfi", "currency", "official_name", "enriched_on",
                                          "ter", "aum", "history_start", "perf_1m", "perf_1y", "perf_3y_ann",
                                          "perf_5y", "perf_10y", "perf_10y_ann",
                                          "vol_1y", "max_drawdown_5y", "yahoo_symbol"])
