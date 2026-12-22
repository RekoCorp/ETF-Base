"""Le suivi d'une semaine sur l'autre, sans compte ni serveur.

- data/winners_history.json : les gagnants de chaque jour (catégorie + enveloppe → ISIN) ;
- changes() : les gagnants qui ont changé sur une période ;
- docs/nouveautes.xml : flux RSS des nouveaux ETF et des changements de gagnants, que l'on peut
  suivre dans n'importe quel lecteur RSS (ou recevoir par e-mail avec un service gratuit).
"""
import datetime as dt
import json
from email.utils import format_datetime
from xml.sax.saxutils import escape

from . import DATA

HISTORY = DATA / "winners_history.json"
KEEP_DAYS = 400
SITE = "https://rekocorp.github.io/ETF-Base/"


def snapshot(rows):
    snap = {}
    for r in rows:
        for p in r.get("picks") or []:
            env, rank = p.split("#")
            if rank == "1":
                snap[f"{r['category']}|{env}"] = {"isin": r["isin"], "name": r["name"]}
    return snap


def record(rows, today=None):
    """Ajoute (ou remplace) les gagnants du jour et renvoie tout l'historique."""
    today = today or dt.date.today().isoformat()
    hist = json.loads(HISTORY.read_text(encoding="utf-8")) if HISTORY.exists() else {}
    hist[today] = snapshot(rows)
    limit = (dt.date.fromisoformat(today) - dt.timedelta(days=KEEP_DAYS)).isoformat()
    hist = {d: v for d, v in sorted(hist.items()) if d >= limit}
    HISTORY.write_text(json.dumps(hist, ensure_ascii=False, indent=1, sort_keys=True), encoding="utf-8")
    return hist


def changes(hist, days=7, today=None):
    """[(date, catégorie, enveloppe, ancien, nouveau)] : changements de gagnant sur `days` jours."""
    today = today or max(hist)
    start = (dt.date.fromisoformat(today) - dt.timedelta(days=days)).isoformat()
    dates = sorted(hist)
    out = []
    for prev, cur in zip(dates, dates[1:]):
        if cur <= start or cur > today:
            continue
        for key in sorted(set(hist[prev]) | set(hist[cur])):
            a, b = hist[prev].get(key), hist[cur].get(key)
            if (a or {}).get("isin") != (b or {}).get("isin"):
                cat, env = key.split("|")
                out.append((cur, cat, env, a, b))
    return out


def _item(title, link, guid, date, text):
    when = format_datetime(dt.datetime.fromisoformat(date).replace(tzinfo=dt.timezone.utc))
    return (f"<item><title>{escape(title)}</title><link>{escape(link)}</link>"
            f"<guid isPermaLink=\"false\">{escape(guid)}</guid><pubDate>{when}</pubDate>"
            f"<description>{escape(text)}</description></item>")


def rss(rows, hist):
    items = []
    for cur, cat, env, a, b in changes(hist, days=30):
        envl = "PEA" if env == "PEA" else "compte-titres"
        title = (f"🏆 Nouveau meilleur {cat} ({envl}) : {b['name']}" if b
                 else f"{cat} ({envl}) : plus de gagnant")
        text = f"Avant : {a['name']} ({a['isin']}). " if a else ""
        text += f"Maintenant : {b['name']} ({b['isin']})." if b else "Aucun ETF ne remplit plus les critères."
        items.append((cur, _item(title, SITE + "#q=" + (b or a)["isin"], f"win-{cur}-{cat}-{env}", cur, text)))
    for r in rows:
        if r.get("is_new") and r.get("found_on"):
            items.append((r["found_on"], _item(
                f"Nouvel ETF : {r['name']}", SITE + "#q=" + r["isin"], "new-" + r["isin"], r["found_on"],
                f"{r['category']} · ISIN {r['isin']} · encours {round((r.get('aum_eur') or 0) / 1e6)} M€"
                + (f" · frais {r['ter']} %" if r.get("ter") not in (None, "") else "")
                + (" · éligible PEA" if r.get("pea") else ""))))
    items.sort(key=lambda t: t[0], reverse=True)
    body = "".join(i for _, i in items[:100])
    return ('<?xml version="1.0" encoding="UTF-8"?>\n<rss version="2.0"><channel>'
            "<title>ETF Base RekoCorp : nouveautés</title>"
            f"<link>{SITE}</link><language>fr</language>"
            "<description>Nouveaux ETF retenus et changements du meilleur ETF de chaque catégorie</description>"
            f"{body}</channel></rss>\n")
