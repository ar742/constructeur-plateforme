"""Quels sites acceptent que leurs documents s'affichent à côté de la page (moteur/gabarits/js/volet.js) ?

Un site peut l'interdire par ses entêtes (« X-Frame-Options », « frame-ancestors »), ou en sortant du cadre par un programme ; une page
ne peut pas le savoir d'elle-même. Le contrôle des liens le relève donc, adresse par adresse (« cadre » : oui ou non), et ce module le
résume par site dans donnees/affichage.json. Un site qui refuse, ou dont on ne sait rien, s'ouvre dans un nouvel onglet.
"""
import re
from urllib.parse import urlsplit

from .donnees import ecrire_json, lire_json

FICHIER = "affichage.json"
# YouTube, Google Drive, arXiv : règles propres, dans volet.js
A_PART = re.compile(r"^((www|m)\.)?youtube\.com$|^youtu\.be$|^drive\.google\.com$|^(www\.)?arxiv\.org$")
SORTIE = re.compile(rb"\btop\s*!==?\s*(window\.)?self\b|\bself\s*!==?\s*(window\.)?top\b|\b(top|parent)\.location(\.href)?\s*=[^=]|\b(top|parent)\.location\.replace\(", re.I)
MOTS = {(True, True): "tout", (True, False): "pdf", (False, True): "pages", (False, False): "aucun"}      # (ses PDF, ses pages)


def refuse(tetes):
    """Ces entêtes (noms en minuscules) interdisent-ils l'affichage dans la page d'un autre site ?"""
    regles = re.findall(r"frame-ancestors([^;,]*)", tetes.get("content-security-policy", ""), re.I)
    if regles:      # les navigateurs ignorent alors X-Frame-Options
        return any(not {"*", "https:", "https://*"} & set(x.lower().split()) for x in regles)
    x = tetes.get("x-frame-options", "").strip().upper()
    return bool(x) and not x.startswith("ALLOWALL")


def cadre(tetes, corps=b"", pdf=False):
    """« oui » ou « non », pour une réponse déjà jugée bonne."""
    if refuse(tetes) or tetes.get("x-cadre") == "non":
        return "non"
    if pdf:      # annoncé autrement que comme un PDF, il serait enregistré au lieu de s'afficher
        return "oui" if tetes.get("content-type", "").split(";")[0].strip().lower() == "application/pdf" else "non"
    return "non" if SORTIE.search(corps) else "oui"


def en_pdf(url):
    return urlsplit(url).path.lower().endswith(".pdf")


def lire(projet):
    d = lire_json(projet.donnees / FICHIER, {}) or {}
    return {"onglet": d.get("onglet", []), "sites": d.get("sites", {}), **{k: d.get(k, []) for k in ("oui", "non", "pdf", "videos")}}


def relever(projet, res, adresses):
    """Résume le contrôle des liens dans donnees/affichage.json. → nombre d'adresses qui s'affichent à côté de la page

    res : {adresse: résultat} ; adresses : celles que le site sert. Ce qu'un contrôle partiel n'a pas revu garde sa valeur ; la liste « onglet »,
    tenue à la main (sites à toujours ouvrir dans un nouvel onglet), n'est pas touchée.
    """
    avant, groupes = lire(projet), {}
    connus = {u: x for u, x in res.items() if x and x.get("cadre")}
    videos = {i for i in avant["videos"] if any(i in u for u in adresses)}
    for u, x in connus.items():
        h = (urlsplit(u).hostname or "").lower()
        m = re.search(r"(?:v=|youtu\.be/|/shorts/|/live/)([\w-]{11})", u) if x.get("type") == "vidéo" else None
        if m:
            (videos.discard if x["cadre"] == "oui" else videos.add)(m.group(1))
        elif not A_PART.match(h):
            groupes.setdefault((h, x.get("type") == "application/pdf"), {})[u] = x["cadre"] == "oui"
    ancien = {v: k for k, v in MOTS.items()}
    hotes = {(urlsplit(u).hostname or "").lower() for u in adresses}
    sites, oui, non = {}, [u for u in avant["oui"] if u in adresses and u not in connus], [u for u in avant["non"] if u in adresses and u not in connus]
    for h in sorted(hotes):
        if A_PART.match(h) or not (h in avant["sites"] or (h, True) in groupes or (h, False) in groupes):
            continue
        etat = []
        for i, pdf in enumerate((True, False)):
            g = groupes.get((h, pdf))
            if g is None:
                etat.append(ancien.get(avant["sites"].get(h), (False, False))[i])
                continue
            bon = 2 * sum(g.values()) > len(g)      # la règle du site ; les adresses qui y font exception sont nommées
            etat.append(bon)
            (non if bon else oui).extend(u for u, v in g.items() if v != bon)
        sites[h] = MOTS[tuple(etat)]
    pdf = {u for u in avant["pdf"] if u in adresses and u not in connus} | {u for u, x in connus.items() if x.get("type") == "application/pdf" and not en_pdf(u)}
    apres = {"onglet": avant["onglet"], "sites": sites, "oui": sorted(oui), "non": sorted(non), "pdf": sorted(pdf), "videos": sorted(videos)}
    if apres != avant:
        ecrire_json(projet.donnees / FICHIER, apres)
    return sum(1 for u in adresses if _affichable(u, res.get(u) or {}, sites))


def _affichable(url, x, sites):
    """Même règle que volet.js ; x : résultat du contrôle, qui peut manquer : la règle du site s'applique alors."""
    p = urlsplit(url)
    h = (p.hostname or "").lower()
    if A_PART.match(h) and "youtu" not in h:
        return p.path.startswith("/file/d/" if "google" in h else ("/abs/", "/pdf/"))
    if x.get("cadre"):
        return x["cadre"] == "oui"
    return x.get("verdict") in ("ok", "refuse") and sites.get(h) in ("tout", "pdf" if en_pdf(url) else "pages")


def pour_le_site(projet, site):
    """Ce que volet.js reçoit (window.AFF) : seulement les sites qui acceptent."""
    d = lire(projet)
    r = {"sites": {h: v for h, v in d["sites"].items() if v != "aucun"}, "google": int(site.get("polices") == "google")}
    r.update({k: d[k] for k in ("onglet", "oui", "non", "pdf", "videos") if d[k]})
    return r
