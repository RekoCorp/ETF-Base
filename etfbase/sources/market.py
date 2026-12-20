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
    return {
        "last_price": round(last, 4),
        "perf_1y": ann(1),
        "perf_3y_ann": ann(3),
        "perf_5y_ann": ann(5),
        "vol_1y": "" if math.isnan(vol) else round(float(vol), 2),
        "max_drawdown_5y": round(float(dd), 2),
        "avg_volume_3m": int(volumes.iloc[-63:].mean()) if volumes is not None and len(volumes) else "",
    }


def fetch(symbol_candidates, period):
    import yfinance as yf  # import local : la validation/les tests n'en dépendent pas
    for sym in symbol_candidates:
        try:
            t = yf.Ticker(sym)
            hist = t.history(period=period, auto_adjust=True)
            if hist.empty or len(hist) < 30:
                continue
            m = _metrics_from_closes(hist["Close"], hist.get("Volume"))
            try:
                info = t.get_info() or {}
            except Exception:
                info = {}
            m["yahoo_symbol"] = sym
            m["quote_currency"] = info.get("currency", "")
            m["aum"] = info.get("totalAssets") or ""
            return m
        except Exception:
            continue
    return {}
