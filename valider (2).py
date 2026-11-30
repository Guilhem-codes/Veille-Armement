#!/usr/bin/env python3
"""Applique tes décisions.
Dans a_valider.json, mets "statut": "valide" ou "rejete" sur chaque proposition.
Ce script verse les validées dans donnees.json (clé "news"), retire les validées et les rejetées
de a_valider.json, et laisse le reste en attente."""
import json, re, datetime as dt

def charger(n, defaut):
    try:
        with open(n, encoding="utf-8") as f: t = f.read()
    except FileNotFoundError:
        print("Fichier absent :", n, "(valeur vide utilisée)"); return defaut
    if not t.strip():
        print("Fichier vide :", n, "(valeur vide utilisée)"); return defaut
    try: return json.loads(t)
    except Exception as e:
        raise SystemExit("%s n'est pas un JSON valide : %s" % (n, e))
def ecrire(n, o):
    with open(n, "w", encoding="utf-8") as f: json.dump(o, f, ensure_ascii=False, indent=1)

def main():
    donnees = charger("donnees.json", {"news": []})
    attente = charger("a_valider.json", {"mise_a_jour": None, "propositions": []})
    if not isinstance(donnees, dict): raise SystemExit("donnees.json doit être un objet {...}")
    donnees.setdefault("news", [])
    if not isinstance(attente, dict): raise SystemExit("a_valider.json doit être un objet {...}")
    attente.setdefault("propositions", [])
    news = donnees["news"]
    liens = {n.get("url") for n in news}
    nums = [int(m.group(1)) for n in news for m in [re.search(r"(\d+)$", n.get("id", ""))] if m]
    suivant = max(nums or [0]) + 1
    reste, ok, rej, dbl = [], 0, 0, 0
    for p in attente["propositions"]:
        s = (p.get("statut") or "").strip().lower()
        if s == "rejete": rej += 1; continue
        if s != "valide": reste.append(p); continue
        if p.get("lien") in liens: dbl += 1; continue
        liens.add(p["lien"])
        news.append({"id": "a-%03d" % suivant, "date": p["date"], "pays": p["pays"], "cat": p["cat"],
                     "domaine": p.get("domaine", ""), "title": p["titre"], "summary": p.get("resume") or "",
                     "source": p.get("media") or "", "url": p["lien"]})
        suivant += 1
        for l in (p.get("autres_liens") or []):
            if l.get("lien") and l["lien"] not in liens: liens.add(l["lien"])
        ok += 1
    attente["propositions"] = reste
    donnees["updated"] = dt.date.today().isoformat()
    ecrire("donnees.json", donnees); ecrire("a_valider.json", attente)
    print("%d validées, %d rejetées, %d doublons ignorés, %d encore en attente" % (ok, rej, dbl, len(reste)))

if __name__ == "__main__": main()
