"""OpenFIGI (Bloomberg) : API gratuite et officielle. ISIN -> cotations (place, ticker).

Sert de preuve d'existence : un ISIN qui ne renvoie plus aucune cotation est suspect.
Clé gratuite optionnelle via la variable d'environnement OPENFIGI_API_KEY.
"""
import os
import time
import requests


def map_isins(isins, cfg):
    key = os.environ.get("OPENFIGI_API_KEY")
    headers = {"Content-Type": "application/json"}
    if key:
        headers["X-OPENFIGI-APIKEY"] = key
    batch = cfg["batch_with_key"] if key else cfg["batch_without_key"]
    pause = cfg["pause_seconds_with_key"] if key else cfg["pause_seconds_without_key"]
    out = {}
    for start in range(0, len(isins), batch):
        chunk = isins[start:start + batch]
        jobs = [{"idType": "ID_ISIN", "idValue": i} for i in chunk]
        for attempt in range(4):
            resp = requests.post(cfg["url"], json=jobs, headers=headers, timeout=30)
            if resp.status_code == 429:
                time.sleep(10 * (attempt + 1))
                continue
            resp.raise_for_status()
            break
        else:
            raise RuntimeError("OpenFIGI : limite de requêtes toujours atteinte après 4 essais")
        for isin, res in zip(chunk, resp.json()):
            data = res.get("data") or []
            out[isin] = {
                "found": bool(data),
                "name": data[0].get("name", "") if data else "",
                "listings": sorted({f"{d.get('exchCode')}:{d.get('ticker')}" for d in data
                                    if d.get("exchCode") and d.get("ticker")}),
            }
        time.sleep(pause)
    return out
