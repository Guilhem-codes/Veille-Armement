#!/usr/bin/env python3
"""Veille armement : collecte quotidienne des actualités (ventes, annonces, innovations, nouveaux modèles) en armement, aéronautique militaire, drones et lutte anti-drone.

1. Lit des flux RSS (recherches Google Actualités en anglais et en français + quelques médias spécialisés).
2. Filtre par mots-clés, retire ce qui est déjà connu.
3. Demande à Gemini (offre gratuite) de trier et structurer les articles retenus.
4. Écrit les PROPOSITIONS dans a_valider.json. Rien n'est ajouté à donnees.json.
"""
import collections, json, os, re, sys, time, datetime as dt
import urllib.parse, urllib.request
import feedparser
try:
    from googlenewsdecoder import gnewsdecoder
except Exception:
    gnewsdecoder = None

JOURS = 3             # on regarde les articles des 3 derniers jours
MAX_ARTICLES = 60     # plafond d'articles envoyés au modèle par exécution
PAR_SOURCE = 4        # plafond d'articles d'un même média par exécution (évite qu'un site domine le fil)
PAR_REQUETE = 10      # articles par requête au modèle
MAX_REQUETES = 6      # plafond de requêtes au modèle par exécution (quota gratuit)
MODELES = [os.environ.get("GEMINI_MODEL", "gemini-flash-lite-latest"), "gemini-flash-latest"]
CLE = os.environ.get("GEMINI_API_KEY", "")

FLUX = [
    "https://breakingdefense.com/feed/",
    "https://thedefensepost.com/feed/",
    "https://defence-industry.eu/feed/",
    "https://defence-blog.com/feed/",
    # médias spécialisés ajoutés (v3) : un flux qui répond mal est simplement ignoré et signalé dans le journal
    "https://www.defensenews.com/arc/outboundfeeds/rss/?outputType=xml",
    "https://www.navalnews.com/feed/",
    "https://www.twz.com/feed",
    "https://www.opex360.com/feed/",
    "https://www.military.africa/feed/",
    "https://zona-militar.com/feed/",
    "https://defencesecurityasia.com/feed/",
    "https://idrw.org/feed/",
    "https://www.airforce-technology.com/feed/",
    "https://www.army-technology.com/feed/",
    "https://www.naval-technology.com/feed/",
]
def gnews(q, hl="en-US", gl="US", ceid="US:en"):
    return "https://news.google.com/rss/search?q=%s&hl=%s&gl=%s&ceid=%s" % (urllib.parse.quote(q + " when:3d"), hl, gl, ceid)
FLUX += [gnews(q) for q in [
    "fighter jet contract", "arms deal signed", "military drone unveiled", "unmanned combat aerial vehicle", "counter-drone system contract",
    "anti-drone system", "loitering munition order", "air defense system contract", "new missile unveiled", "defence procurement contract awarded",
    "defense export deal", "frigate OR submarine contract", "armoured vehicle contract", "attack helicopter order", "military aircraft first flight",
    "Baykar", "Rheinmetall contract", "Lockheed Martin contract", "Anduril", "Ukraine drone production", "China unveils military drone OR fighter",
    "India defence ministry signs contract", "Turkey defense industry export", "South Korea defense export", "Israel defense export deal",
    "Gulf defense deal drones", "Europe defence industry drones contract", "interceptor drone",
]]
FLUX += [gnews(q, "fr", "FR", "FR:fr") for q in [
    "contrat armement", "commande Rafale", "drone militaire", "lutte anti-drone", "industrie de défense contrat", "DGA commande", "avion de combat commande",
]]
# v3 : rééquilibrage géographique et linguistique (le fil était très centré sur les États-Unis)
FLUX += [gnews(q, "es-419", "MX", "MX:es-419") for q in ["contrato defensa drones", "adquisición aviones militares", "fragata submarino contrato", "sistema antidrones"]]
FLUX += [gnews(q, "pt-BR", "BR", "BR:pt-419") for q in ["contrato defesa Força Aérea", "drones militares aquisição", "blindados Exército compra"]]
FLUX += [gnews(q, "tr", "TR", "TR:tr") for q in ["savunma sanayii ihracat sözleşme", "SİHA İHA teslimat", "Baykar ihracat"]]
FLUX += [gnews(q, "de", "DE", "DE:de") for q in ["Rüstung Auftrag Bundeswehr Bestellung", "Drohnen Bundeswehr Vertrag"]]
FLUX += [gnews(q, "en-IN", "IN", "IN:en") for q in ["India defence deal drones", "DRDO test missile OR drone"]]
FLUX += [gnews(q, "ja", "JP", "JP:ja") for q in ["防衛装備 契約 ドローン"]]
FLUX += [gnews(q, "ko", "KR", "KR:ko") for q in ["방산 수출 계약"]]
FLUX += [gnews(q, "en-ZA", "ZA", "ZA:en") for q in ["Africa military drones acquisition", "African air force new aircraft deal"]]
FLUX += [gnews(q, "en-AU", "AU", "AU:en") for q in ["Indo-Pacific defence contract drones", "Australia Japan Philippines Indonesia defence acquisition"]]

SUJET = re.compile(r"(aircraft|fighter|jet\b|drone|uav|ucav|unmanned|missile|air defen[cs]e|counter-drone|counter-uas|c-uas|anti-drone|frigate|submarine|destroyer|corvette|"
    r"tank|armou?red|howitzer|artillery|munition|radar|weapon|arms\b|defen[cs]e|military|helicopter|rifle|warship|torpedo|"
    r"avion de combat|armement|chasseur|drone|sous-marin|frégate|char |blindé|hélicoptère|défense|militaire|missile|munition|"
    r"dron(?:es)?\b|misil|aeronave|avion(?:es)? (?:de combate|militar)|fragata|submarino|blindado|defensa|defesa|míssil|"
    r"savunma|siha|iha\b|füze|silah|zırhlı|"
    r"rüstung|drohne|kampfjet|panzer|fregatte|u-boot|"
    r"防衛|ドローン|無人機|방산|무인기|미사일)", re.I)
EVT = re.compile(r"(contract|order|deal|sign|unveil|reveal|launch|deliver|procure|export|test|first flight|enter|commission|award|acquire|acquisition|develop|"
    r"inaugurat|produc|buy|purchase|select|choose|agreement|"
    r"contrat|commande|dévoil|devoil|livraison|exporte|essai|premier vol|mise en service|acquisition|signe|lance|choisit|accord|"
    r"contrato|adquisici|compra|firma|entrega|aquisi|sözleşme|ihracat|teslimat|anlaşma|"
    r"vertrag|auftrag|bestell|lieferung|beschaff|"
    r"契約|導入|納入|계약|수출|도입)", re.I)
class MOTS:
    @staticmethod
    def search(t): return bool(SUJET.search(t) and EVT.search(t))

A2 = {"AW":533,"AF":4,"AO":24,"AI":660,"AX":248,"AL":8,"AD":20,"AE":784,"AR":32,"AM":51,"AS":16,"AQ":10,"TF":260,"AG":28,"AU":36,"AT":40,"AZ":31,"BI":108,"BE":56,"BJ":204,"BQ":535,"BF":854,"BD":50,"BG":100,"BH":48,"BS":44,"BA":70,"BL":652,"BY":112,"BZ":84,"BM":60,"BO":68,"BR":76,"BB":52,"BN":96,"BT":64,"BV":74,"BW":72,"CF":140,"CA":124,"CC":166,"CH":756,"CL":152,"CN":156,"CI":384,"CM":120,"CD":180,"CG":178,"CK":184,"CO":170,"KM":174,"CV":132,"CR":188,"CU":192,"CW":531,"CX":162,"KY":136,"CY":196,"CZ":203,"DE":276,"DJ":262,"DM":212,"DK":208,"DO":214,"DZ":12,"EC":218,"EG":818,"ER":232,"EH":732,"ES":724,"EE":233,"ET":231,"FI":246,"FJ":242,"FK":238,"FR":250,"FO":234,"FM":583,"GA":266,"GB":826,"GE":268,"GG":831,"GH":288,"GI":292,"GN":324,"GP":312,"GM":270,"GW":624,"GQ":226,"GR":300,"GD":308,"GL":304,"GT":320,"GF":254,"GU":316,"GY":328,"HK":344,"HM":334,"HN":340,"HR":191,"HT":332,"HU":348,"ID":360,"IM":833,"IN":356,"IO":86,"IE":372,"IR":364,"IQ":368,"IS":352,"IL":376,"IT":380,"JM":388,"JE":832,"JO":400,"JP":392,"KZ":398,"KE":404,"KG":417,"KH":116,"KI":296,"KN":659,"KR":410,"KW":414,"LA":418,"LB":422,"LR":430,"LY":434,"LC":662,"LI":438,"LK":144,"LS":426,"LT":440,"LU":442,"LV":428,"MO":446,"MF":663,"MA":504,"MC":492,"MD":498,"MG":450,"MV":462,"MX":484,"MH":584,"MK":807,"ML":466,"MT":470,"MM":104,"ME":499,"MN":496,"MP":580,"MZ":508,"MR":478,"MS":500,"MQ":474,"MU":480,"MW":454,"MY":458,"YT":175,"NA":516,"NC":540,"NE":562,"NF":574,"NG":566,"NI":558,"NU":570,"NL":528,"NO":578,"NP":524,"NR":520,"NZ":554,"OM":512,"PK":586,"PA":591,"PN":612,"PE":604,"PH":608,"PW":585,"PG":598,"PL":616,"PR":630,"KP":408,"PT":620,"PY":600,"PS":275,"PF":258,"QA":634,"RE":638,"RO":642,"RU":643,"RW":646,"SA":682,"SD":729,"SN":686,"SG":702,"GS":239,"SH":654,"SJ":744,"SB":90,"SL":694,"SV":222,"SM":674,"SO":706,"PM":666,"RS":688,"SS":728,"ST":678,"SR":740,"SK":703,"SI":705,"SE":752,"SZ":748,"SX":534,"SC":690,"SY":760,"TC":796,"TD":148,"TG":768,"TH":764,"TJ":762,"TK":772,"TM":795,"TL":626,"TO":776,"TT":780,"TN":788,"TR":792,"TV":798,"TW":158,"TZ":834,"UG":800,"UA":804,"UM":581,"UY":858,"US":840,"UZ":860,"VA":336,"VC":670,"VE":862,"VG":92,"VI":850,"VN":704,"VU":548,"WF":876,"WS":882,"YE":887,"ZA":710,"ZM":894,"ZW":716,"XK":-1}

def charger(chemin, defaut):
    try:
        with open(chemin, encoding="utf-8") as f: return json.load(f)
    except FileNotFoundError: return defaut

def jour(d):
    try: return ["lundi","mardi","mercredi","jeudi","vendredi","samedi","dimanche"][dt.date.fromisoformat(d).weekday()]
    except Exception: return "jour inconnu"

def nettoyer(t): return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", t or "")).strip()

def vrai_lien(u):
    if gnewsdecoder and "news.google.com" in u:
        try:
            r = gnewsdecoder(u, interval=2)
            if (r.get("status") or r.get("success")) and r.get("decoded_url"): return r["decoded_url"]
            print("  décodage refusé :", str(r.get("message", r))[:120])
        except Exception as e: print("décodage impossible :", str(e)[:80])
    return u

def source_lettre(url, nom):
    t = (url + " " + nom).lower()
    if re.search(r"reuters|apnews|\bap\b|afp|\.gov|\.mil\b|gouv\.fr|defense\.gov|\.gov\.|ministry of defen|bundeswehr|sipri", t): return "A"
    if re.search(r"janes|flightglobal|flight global|defense ?news|breaking ?defense|defence ?web|naval ?news|the war zone|twz|shephard|aviation ?week|bbc|bloomberg|financial times|"
                 r"al ?jazeera|nytimes|the ?guardian|lemonde|lefigaro|france24|opex360|zone ?militaire|dw\.com|kyiv ?independent|timesofisrael|hindustan|the hindu|nikkei|yonhap|anadolu|daily ?sabah", t): return "B"
    return "C"

def collecter():
    limite = dt.datetime.now(dt.timezone.utc).replace(tzinfo=None) - dt.timedelta(days=JOURS)
    vus, out = set(), []
    for u in FLUX:
        try:
            req = urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36",
                                                     "Accept": "application/rss+xml, application/xml, text/xml, */*"})
            with urllib.request.urlopen(req, timeout=30) as r: f = feedparser.parse(r.read())
        except Exception as e: print("ECHEC flux (%s) : %s" % (str(e)[:80], u[:110])); continue
        if not f.entries: print("VIDE (0 article dans le flux) :", u[:110]); continue
        n = 0
        for rang, e in enumerate(f.entries):
            lien = e.get("link", "")
            if not lien or lien in vus: continue
            d = e.get("published_parsed") or e.get("updated_parsed")
            if d and dt.datetime(*d[:6]) < limite: continue
            titre, resume = nettoyer(e.get("title")), nettoyer(e.get("summary"))[:600]
            if not MOTS.search(titre + " " + resume): continue
            vus.add(lien); n += 1
            out.append(dict(rang=rang, titre=titre, resume=resume, lien=lien,
                            media=nettoyer(getattr(e, "source", {}).get("title", "")) or f.feed.get("title", ""),
                            publie=dt.datetime(*d[:6]).strftime("%Y-%m-%d") if d else ""))
        print("OK %3d retenus sur %3d lus : %s" % (n, len(f.entries), u[:110]))
    return equilibrer(out)

def equilibrer(arts):
    """Plafonne le nombre d'articles par média puis fait tourner les sources : sans cela, quelques sites très prolifiques
    (ou les requêtes en anglais sur les États-Unis) remplissent à eux seuls les %d places disponibles.""" % MAX_ARTICLES
    cle = lambda a: (a["media"] or urllib.parse.urlparse(a["lien"]).netloc).strip().lower()
    compte, garde, tour = collections.Counter(), [], {}
    for a in sorted(arts, key=lambda a: a["rang"]):
        k = cle(a)
        if compte[k] >= PAR_SOURCE: continue
        compte[k] += 1; tour[id(a)] = compte[k]; garde.append(a)
    garde.sort(key=lambda a: (tour[id(a)], a["rang"]))
    print("équilibrage : %d articles retenus sur %d, %d médias différents" % (len(garde), len(arts), len(compte)))
    return garde

PROMPT = """Tu aides à tenir une veille mondiale sur l'armement, l'aéronautique militaire, les drones militaires et la lutte anti-drone (ventes, contrats, annonces de programmes, innovations, nouveaux modèles, livraisons, entrées en service, essais).
Retiens un article seulement s'il décrit un FAIT PRÉCIS et récent : contrat ou commande signés, vente ou exportation, accord d'achat ou de coopération industrielle, annonce d'un programme, dévoilement d'un nouveau modèle ou prototype, premier vol, essai notable, livraison, entrée en service, production en série, innovation technique, choix d'un équipement par un État.
EXCLUS : comptes rendus d'opérations (frappes, pertes, bilans de combat), analyses d'opinion sans fait nouveau, cours de Bourse, résultats financiers sans contrat précis, budgets généraux sans équipement nommé, jeux vidéo, fiction, rappels d'événements anciens, simples rumeurs sans source identifiée (sauf si l'article le dit clairement, alors écris-le dans "resume").
LANGUES : les articles peuvent être en anglais, français, espagnol, portugais, turc, allemand, japonais, coréen ou autre ; écris toujours le titre et le résumé en français.
DOUBLONS : si plusieurs articles décrivent le même fait, ne produis qu'UN objet et mets dans "autres" la liste des numéros des autres articles.
DATES : "date" est la date du FAIT, pas celle de la publication. Chaque article indique sa date de publication et son jour de la semaine ; calcule la date réelle si l'article dit « hier », « jeudi », etc. Si tu ne peux pas la déduire, mets null.
Réponds UNIQUEMENT par un tableau JSON, un objet par fait retenu, avec ces champs :
- "n" : numéro de l'article principal
- "autres" : liste de numéros (peut être vide)
- "titre" : titre court en français qui nomme le pays, l'entreprise ou l'acheteur et le matériel
- "date" : AAAA-MM-JJ ou null
- "cat" : "vente" (contrat, commande, vente, export), "nouveau" (nouveau modèle, prototype, premier vol, essai, livraison, entrée en service, innovation), "antidrone" (tout ce qui concerne la lutte anti-drone, prioritaire sur les autres), ou "programme" (annonce de programme, accord, coopération, budget visant un équipement précis)
- "domaine" : l'un de "Aéronautique", "Drones", "Anti-drone", "Naval", "Terrestre", "Missiles et défense aérienne", "Munitions", "Spatial", "Électronique", "Armement"
- "pays" : liste de 1 à 3 codes pays ISO 3166-1 alpha-2 (ex. "FR", "US", "TR") : l'État acheteur, l'État du fabricant ou de l'industriel, l'État concerné. Jamais "EU" ni un code inventé.
- "resume" : 2 à 4 phrases factuelles en français, uniquement ce que dit l'article (montants, quantités, délais si indiqués). Ne complète jamais de mémoire.
- "incomplet" : true si une information essentielle manque
N'invente rien : si une information manque, mets null. Si aucun article ne convient, réponds [].

ARTICLES :
"""

def appeler(articles, debut):
    texte = PROMPT + "\n".join("[%d] %s | %s | publié %s (%s)\n%s" % (debut + i, a["titre"], a["media"], a["publie"], jour(a["publie"]), a["resume"]) for i, a in enumerate(articles))
    corps = json.dumps({"contents": [{"parts": [{"text": texte}]}],
                        "generationConfig": {"temperature": 0.1, "responseMimeType": "application/json"}}).encode()
    for modele in MODELES:
        url = "https://generativelanguage.googleapis.com/v1beta/models/%s:generateContent" % modele
        for essai in range(4):
            req = urllib.request.Request(url, corps, {"Content-Type": "application/json", "x-goog-api-key": CLE})
            try:
                with urllib.request.urlopen(req, timeout=90) as r:
                    rep = json.load(r)
                t = rep["candidates"][0]["content"]["parts"][0]["text"]
                return json.loads(re.sub(r"^```(?:json)?|```$", "", t.strip()).strip())
            except urllib.error.HTTPError as e:
                msg = e.read().decode(errors="ignore")[:200].replace("\n", " ")
                print("Erreur Gemini %s (%s), essai %d : %s" % (e.code, modele, essai + 1, msg))
                if e.code in (429, 500, 502, 503, 504) and essai < 3: time.sleep(30 * (essai + 1)); continue
                break
            except Exception as e:
                print("Erreur (%s) :" % modele, e)
                if essai < 3: time.sleep(10); continue
                break
    return None

def main():
    if not CLE: sys.exit("GEMINI_API_KEY absente : vérifie le secret GitHub.")
    donnees = charger("donnees.json", {"news": []})
    attente = charger("a_valider.json", {"mise_a_jour": None, "propositions": []})
    vus = charger("vus.json", {})                      # lien -> date d'examen
    aujourdhui = dt.date.today()
    vus = {k: v for k, v in vus.items() if (aujourdhui - dt.date.fromisoformat(v)).days <= 14}
    connus = {n.get("url") for n in donnees.get("news", [])} | {p.get("lien") for p in attente["propositions"]} | set(vus)
    cand = [a for a in collecter() if a["lien"] not in connus][:MAX_ARTICLES]
    for a in cand:
        a["lien_google"] = a["lien"]; a["lien"] = vrai_lien(a["lien"])
        if "news.google.com" in a["lien_google"]: time.sleep(0.5)
    arts = [a for a in cand if a["lien"] not in connus and a["lien"] not in vus]
    print("décodeur de liens Google disponible :", bool(gnewsdecoder))
    print(len(arts), "articles nouveaux envoyés au modèle")
    ajoutes, echecs = 0, 0
    for k in range(0, min(len(arts), PAR_REQUETE * MAX_REQUETES), PAR_REQUETE):
        lot = arts[k:k + PAR_REQUETE]
        res = appeler(lot, k)
        if res is None:
            echecs += 1; print("Lot %d ignoré (le modèle n'a pas répondu)." % (k // PAR_REQUETE + 1))
            if echecs >= 2: print("Arrêt après 2 échecs consécutifs."); break
            continue
        echecs = 0
        for a in lot: vus[a["lien"]] = aujourdhui.isoformat()
        gardes = set()
        for r in res:
            try: gardes.add(int(r["n"])); gardes |= {int(x) for x in (r.get("autres") or [])}
            except Exception: pass
        for i, a in enumerate(lot):
            print("  %s %s | %s" % ("RETENU " if (k + i) in gardes else "rejeté ", a["titre"][:100], a["media"]))
        for r in res:
            try: a = arts[int(r["n"])]
            except Exception: continue
            autres = []
            for x in (r.get("autres") or []):
                try: autres.append(arts[int(x)])
                except Exception: pass
            pays = []
            for cc in (r.get("pays") or []):
                num = A2.get(str(cc).strip().upper())
                if num and num > 0 and num not in pays: pays.append(num)
            if not pays: continue
            attente["propositions"].append({
                "date": r.get("date") or a["publie"], "date_incertaine": not r.get("date"),
                "titre": r.get("titre") or a["titre"], "cat": r.get("cat") if r.get("cat") in ("vente", "nouveau", "antidrone", "programme") else "programme",
                "domaine": r.get("domaine") or "", "pays": pays[:3],
                "resume": r.get("resume"), "incomplet": bool(r.get("incomplet")),
                "src": source_lettre(a["lien"], a["media"]),
                "media": a["media"], "lien": a["lien"],
                "autres_liens": [{"media": x["media"], "lien": x["lien"]} for x in autres],
                "ajoute_le": aujourdhui.isoformat(), "statut": "à vérifier"})
            ajoutes += 1
        time.sleep(5)
    attente["mise_a_jour"] = aujourdhui.isoformat()
    for nom, obj in (("a_valider.json", attente), ("vus.json", vus)):
        with open(nom, "w", encoding="utf-8") as f: json.dump(obj, f, ensure_ascii=False, indent=1)
    print(ajoutes, "propositions ajoutées ; total en attente :", len(attente["propositions"]))

if __name__ == "__main__": main()
