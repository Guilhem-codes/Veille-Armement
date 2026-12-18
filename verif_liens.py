#!/usr/bin/env python3
"""Vérifie les liens sources du registre et des profils pays.
Écrit verification.json : {"date": "...", "liens": {url: {"ok": bool, "code": int|None}}}
Lancement : python verif_liens.py   (depuis la racine du dépôt)
Les erreurs réseau ou 403/429 sont notées 'ok': null (indécis), jamais 'cassé'."""
import json, glob, datetime, concurrent.futures as cf, urllib.request, urllib.error

def liens():
    s = set()
    for f in glob.glob("registre/*.json"):
        try:
            for x in json.load(open(f, encoding="utf-8")):
                for u in x.get("sources") or []:
                    if isinstance(u, str) and u.startswith("http"): s.add(u)
        except Exception as e:
            print("ILLISIBLE", f, e)
    return sorted(s)

def test(u):
    for m in ("HEAD", "GET"):
        try:
            r = urllib.request.Request(u, method=m, headers={"User-Agent": "Mozilla/5.0 veille-armement"})
            with urllib.request.urlopen(r, timeout=15) as resp:
                return u, {"ok": True, "code": resp.status}
        except urllib.error.HTTPError as e:
            if e.code in (404, 410): return u, {"ok": False, "code": e.code}
            if m == "GET": return u, {"ok": None, "code": e.code}
        except Exception:
            if m == "GET": return u, {"ok": None, "code": None}
    return u, {"ok": None, "code": None}

if __name__ == "__main__":
    L = liens(); print(len(L), "liens")
    with cf.ThreadPoolExecutor(12) as ex: res = dict(ex.map(test, L))
    json.dump({"date": datetime.date.today().isoformat(), "liens": res}, open("verification.json", "w"), ensure_ascii=False, indent=0)
    print("cassés :", sum(1 for v in res.values() if v["ok"] is False), "| indécis :", sum(1 for v in res.values() if v["ok"] is None))
