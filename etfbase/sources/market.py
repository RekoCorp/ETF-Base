"""Données de marché via yfinance (Yahoo Finance, gratuit mais NON officiel).

On ne fait confiance qu'aux cours de clôture, et on calcule nous-mêmes perf, volatilité et
drawdown : c'est plus fiable que les champs "info" de Yahoo, souvent vides pour l'Europe.
"""
import math


def _metrics_from_closes(closes, volumes):
    c = closes.dropna()
    if len(c) < 30:
        return {}
    last = float(c.iloc[-1])

    def ann(years):
        days = int(252 * years)
        if len(c) <= days:
            return ""
        total = last / float(c.iloc[-days - 1])
        return round((total ** (1 / years) - 1) * 100, 2)

    rets = c.pct_change().dropna()
    vol = rets.iloc[-252:].std() * math.sqrt(252) * 100 if len(rets) >= 60 else float("nan")
    dd = (c / c.cummax() - 1).min() * 100
    def cum(days):
        """Performance cumulée sur `days` séances (dividendes réinvestis : cours ajustés)."""
        if len(c) <= days:
            return ""
        return round((last / float(c.iloc[-days - 1]) - 1) * 100, 2)

    return {
        "last_price": round(last, 4),
        "perf_1m": cum(21),
        "perf_5y": cum(1260),
        "perf_10y": cum(2520),
        "perf_10y_ann": ann(10),
        "perf_1y": ann(1),
        "perf_3y_ann": ann(3),
        "perf_5y_ann": ann(5),
        "vol_1y": "" if math.isnan(vol) else round(float(vol), 2),
        "max_drawdown_5y": round(float(dd), 2),
        "avg_volume_3m": int(volumes.iloc[-63:].mean()) if volumes is not None and len(volumes) else "",
    }


def correlation(closes, bench_closes, weeks=52):
    """Corrélation des rendements hebdomadaires sur 1 an (hebdo : neutralise les décalages
    horaires entre places de cotation)."""
    if closes is None or bench_closes is None:
        return ""
    def weekly(c):
        c = c.dropna().copy()
        c.index = c.index.tz_localize(None) if getattr(c.index, "tz", None) else c.index
        return c.resample("W-FRI").last().pct_change().dropna()
    a, b = weekly(closes), weekly(bench_closes)
    joined = a.to_frame("a").join(b.to_frame("b"), how="inner").iloc[-weeks:]
    if len(joined) < 26:
        return ""
    return round(float(joined["a"].corr(joined["b"])), 2)


def portfolio_closes(positions, period):
    """Indice synthétique du portefeuille : rendements quotidiens pondérés, rebalancé chaque jour."""
    import pandas as pd
    def w(p):
        return float(p.get("value_eur") or p.get("weight") or 0)
    total = sum(w(p) for p in positions) or 0
    if total <= 0:
        return None
    rets = []
    for p in positions:
        c = history(p["symbol"], period)
        if c is None:
            return None  # une position manquante fausserait tout : on préfère ne rien afficher
        c.index = c.index.tz_localize(None) if getattr(c.index, "tz", None) else c.index
        c.index = c.index.normalize()
        rets.append(c.pct_change().rename(p["symbol"]) * w(p) / total)
    # La crypto cote 7 j/7 : on ne garde que les jours communs à toutes les positions.
    port = pd.concat(rets, axis=1, join="inner").dropna().sum(axis=1)
    return (1 + port).cumprod()


PREFERRED = (".DE", ".PA", ".AS", ".MI", ".F", ".L", ".SW")


def european(symbols):
    """Seulement les cotations européennes (symbole Yahoo avec suffixe de bourse : .DE, .PA…).
    Un symbole sans suffixe est une cotation américaine : pour un ETF UCITS, c'est presque
    toujours son JUMEAU américain (même ticker, ex. SMH, COPX, GRID), dont l'encours, l'âge et
    les performances n'ont rien à voir avec la version européenne."""
    return [s for s in symbols if "." in s]


def resolve_symbols(isin, limit=6):
    """Symboles Yahoo d'un ISIN (pour un ETF vu seulement dans FIRDS, sans ticker connu)."""
    import yfinance as yf
    try:
        quotes = yf.Search(isin, max_results=10).quotes or []
    except Exception:
        return []
    syms = european([q.get("symbol", "") for q in quotes if q.get("symbol")])
    syms.sort(key=lambda s: next((i for i, sfx in enumerate(PREFERRED) if s.endswith(sfx)), len(PREFERRED)))
    return syms[:limit]


def history(symbol, period):
    import yfinance as yf
    try:
        h = yf.Ticker(symbol).history(period=period, auto_adjust=True)
        return h["Close"] if not h.empty else None
    except Exception:
        return None


def fetch(symbol_candidates, period, enough_rows=2520):
    """Essaie chaque cotation et garde celle dont l'historique est le plus long : la première
    trouvée est souvent une cotation récente (ex. un listing Paris ouvert il y a un an),
    ce qui fausse la perf longue et le critère d'ancienneté (ch. 69)."""
    import yfinance as yf  # import local : la validation/les tests n'en dépendent pas
    best_sym, best_hist, best_t = None, None, None
    for sym in european(symbol_candidates):
        try:
            t = yf.Ticker(sym)
            hist = t.history(period=period, auto_adjust=True)
        except Exception:
            continue
        if hist.empty or len(hist) < 30:
            continue
        if best_hist is None or len(hist) > len(best_hist):
            best_sym, best_hist, best_t = sym, hist, t
        if len(hist) >= enough_rows:  # historique complet sur la période : inutile de chercher plus
            break
    if best_hist is None:
        return {}
    m = _metrics_from_closes(best_hist["Close"], best_hist.get("Volume"))
    try:
        info = best_t.get_info() or {}
    except Exception:
        info = {}
    m["yahoo_symbol"] = best_sym
    m["_closes"] = best_hist["Close"]
    m["history_start"] = str(best_hist.index[0].date())
    m["quote_currency"] = info.get("currency", "")
    m["long_name"] = info.get("longName") or ""
    m["aum"] = info.get("totalAssets") or ""
    ter = info.get("netExpenseRatio") or info.get("annualReportExpenseRatio")
    m["ter_yahoo"] = round(float(ter), 3) if ter not in (None, "") else ""
    return m
