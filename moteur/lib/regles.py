"""Les règles du modèle, vérifiées sur les données avant toute génération.

Une ERREUR empêche l'export. Une ALERTE est affichée et laissée au jugement.
"""
import re
from urllib.parse import urlsplit

from .donnees import NATURES, TYPES_SOURCES, couples

CONNEXION = re.compile(r"/(login|signin|sign-in|connexion|wp-login|cas/|auth/)|accounts\.google\.com", re.I)
FORCE = re.compile(r"[?&](download|dl|forcedownload|export)=(1|true|download)|/app/download/|[?&]action=download", re.I)


def hote(url):
    h = (urlsplit(url).hostname or "").lower()
    return h[4:] if h.startswith("www.") else h


def url_interdite(url):
    """Raison pour laquelle une adresse ne peut pas être servie, ou None."""
    if not url:
        return "adresse vide"
    if url.startswith("http://"):
        return "adresse en http (https obligatoire)"
    if not url.startswith("https://"):
        return "adresse incomplète"
    if re.search(r"\s", url):
        return "espace dans l'adresse (écrire %20)"
    if FORCE.search(url):
        return "téléchargement forcé"
    if CONNEXION.search(url):
        return "page derrière une connexion"
    if re.search(r"\.(zip|rar|7z|exe|docm|xlsm)(\?|$)", url, re.I):
        return "archive ou fichier exécutable"
    return None


def normaliser(url):
    """Forme comparable d'une adresse (doublons) : sans ancre de page, sans barre finale, sans www."""
    u = url.split("#", 1)[0].rstrip("/")
    return re.sub(r"^https?://(www\.)?", "", u).lower()


def verifier(projet):
    """→ (erreurs, alertes, chiffres)"""
    err, ale = [], []
    site = projet.site()
    progs = projet.programmes(site)
    fil = {f["id"] for f in site["filieres"]}
    dom = {d["id"] for d in site["domaines"]}
    bq = {b["id"]: b for b in site["banques"]}
    types = {t["id"] for t in site["types_ressources"]}
    for nom, ens in (("filières", site["filieres"]), ("domaines", site["domaines"]), ("banques", site["banques"])):
        for x in ens:
            if not re.fullmatch(r"[A-Za-z0-9_-]+", x["id"]):
                err.append("site.json, %s : l'identifiant « %s » ne doit contenir que lettres, chiffres et tirets" % (nom, x["id"]))
    for f in site["filieres"]:
        for i in f.get("inclut", []):
            if i not in fil:
                err.append("site.json : la filière « %s » inclut « %s », qui n'existe pas" % (f["id"], i))
    if not site["domaines"]:
        err.append("site.json : aucun domaine")

    # P0 — programmes
    ids, chapitres, matiere = {}, {}, {}
    fichiers = {}
    for k, p in progs.items():
        fichiers.setdefault(id(p.get("chapitres")), []).append(k)
        if p.get("officiel", {}).get("url"):
            r = url_interdite(p["officiel"]["url"])
            if r:
                err.append("programme %s--%s : programme officiel, %s" % (k[0], k[1], r))
        else:
            ale.append("programme %s--%s : pas de lien vers le programme officiel" % k)
        vus = set()
        for c in p.get("chapitres", []):
            if not c.get("id") or not c.get("titre"):
                err.append("programme %s--%s : chapitre sans id ou sans titre" % k)
                continue
            for i, t in [(c["id"], c["titre"])] + [(n["id"], n["titre"]) for n in c.get("notions", [])]:
                if i in vus:
                    err.append("programme %s--%s : identifiant en double « %s »" % (k[0], k[1], i))
                vus.add(i)
                ids[i] = t
            if matiere.setdefault(c["id"], k[1]) != k[1]:
                err.append("programme %s--%s : le chapitre « %s » porte le même identifiant qu'un chapitre de %s" % (k[0], k[1], c["id"], matiere[c["id"]]))
            chapitres[c["id"]] = c
    for k in couples(site):
        if k not in progs:
            ale.append("pas de programme pour %s · %s" % k)

    # sources
    sources = {}
    for o in projet.table("sources"):
        if o["id"] in sources:
            err.append("sources : « %s » en double" % o["id"])
        sources[o["id"]] = o
        if o["type"] not in TYPES_SOURCES:
            err.append("sources : « %s », type « %s » inconnu (%s)" % (o["id"], o["type"], ", ".join(TYPES_SOURCES)))
        r = url_interdite(o["url"])
        if r:
            err.append("sources : « %s », %s" % (o["id"], r))
    hotes_off = {h for o in sources.values() if o["type"] == "officiel" for h in o["hotes"].split()} | \
                {hote(o["url"]) for o in sources.values() if o["type"] == "officiel"}
    ecartes = {normaliser(o["url"]): o["raison"] for o in projet.table("ecartes")}

    def ctrl_url(ou, url, src):
        r = url_interdite(url)
        if r:
            err.append("%s : %s — %s" % (ou, r, url))
        elif normaliser(url) in ecartes:
            err.append("%s : adresse écartée (%s) — %s" % (ou, ecartes[normaliser(url)], url))
        if src and src not in sources:
            err.append("%s : source « %s » absente de sources.tsv" % (ou, src))

    # P1 — ressources
    res = [o for o in projet.table("ressources") if o["etat"] != "retire"]
    vus = {}
    for o in res:
        ou = "ressources, « %s »" % (o["libelle"] or o["url"])
        ctrl_url(ou, o["url"], o["source"])
        if o["type"] not in types:
            err.append("%s : type « %s » inconnu (%s)" % (ou, o["type"], ", ".join(sorted(types))))
        for c in o["cible"].split():
            if c not in ids:
                err.append("%s : notion « %s » absente des programmes" % (ou, c))
            k = (c, o["url"])
            if k in vus:
                err.append("%s : même lien deux fois sur « %s »" % (ou, c))
            vus[k] = 1
        if not o["libelle"]:
            err.append("%s : libellé vide" % ou)
        elif len(o["libelle"]) > 60:
            ale.append("%s : libellé long (%d caractères)" % (ou, len(o["libelle"])))
        if hote(o["url"]) in {hote(b.get("site") or "") for b in site["banques"]} and re.search(r"sujet|enonce|annale|rapport", o["url"], re.I):
            ale.append("%s : sujet ou rapport officiel ? Sa place est dans les annales (P2) — %s" % (ou, o["url"]))

    # P2 — épreuves, documents
    eps = {}
    for o in projet.table("epreuves"):
        if o["id"] in eps:
            err.append("epreuves : « %s » en double" % o["id"])
        eps[o["id"]] = o
        ou = "epreuves, « %s »" % o["id"]
        if o["banque"] not in bq:
            err.append("%s : banque « %s » absente de site.json" % (ou, o["banque"]))
        if not re.fullmatch(r"(19|20)\d\d", o["annee"]):
            err.append("%s : année « %s »" % (ou, o["annee"]))
        if o["vue"] not in ("ecrits", "oraux"):
            err.append("%s : vue « %s » (ecrits ou oraux)" % (ou, o["vue"]))
        for x, ens, n in ((o["filieres"], fil, "filière"), (o["domaines"], dom, "domaine")):
            for y in x.split():
                if y != "*" and y not in ens:
                    err.append("%s : %s « %s » inconnu(e)" % (ou, n, y))
            if not x:
                err.append("%s : %s vide" % (ou, n))
    docs = [o for o in projet.table("documents") if o["etat"] != "retire"]
    par_ep, par_url = {}, {}
    for o in docs:
        ou = "documents, « %s » %s" % (o["epreuve"], o["nature"])
        if o["epreuve"] not in eps:
            err.append("%s : épreuve absente de epreuves.tsv" % ou)
            continue
        if o["nature"] not in NATURES:
            err.append("%s : nature inconnue (%s)" % (ou, ", ".join(NATURES)))
        ctrl_url(ou, o["url"], o["source"])
        if len(o["libelle"]) > 28:
            ale.append("%s : libellé de bouton long « %s » (28 caractères au plus)" % (ou, o["libelle"]))
        par_ep.setdefault(o["epreuve"], []).append(o)
        if o["nature"] == "enonce":
            par_url.setdefault(o["url"], set()).add(o["epreuve"])
    for u, e in par_url.items():
        if len(e) > 1 and "#" not in u:
            ale.append("même énoncé sur %d lignes (épreuve commune = une seule ligne ?) : %s" % (len(e), ", ".join(sorted(e))))
    for i, o in eps.items():
        L = par_ep.get(i, [])
        if not L:
            ale.append("épreuve sans document : %s" % i)
        for x in L:
            if x["nature"] in ("enonce", "rapport") and hotes_off and hote(x["url"]) not in hotes_off and bq.get(o["banque"], {}).get("officiel"):
                ale.append("%s : %s pris hors du site officiel (%s) — l'officiel prime" % (i, x["nature"], hote(x["url"])))

    # concordances
    conc = projet.table("concordances")
    for o in conc:
        if o["chapitre"] not in ids:
            err.append("concordances : notion « %s » absente des programmes" % o["chapitre"])
        if o["epreuve"] not in eps:
            err.append("concordances : épreuve « %s » absente de epreuves.tsv" % o["epreuve"])
    # liens cassés confirmés
    etat = projet.liens()
    from .liens import adresses
    servis = adresses(projet)      # toutes les adresses du site, sans leur ancre « #page=… »
    for u in sorted(servis):
        v = etat.get(u, {}).get("verdict")
        if v in ("casse", "telechargement", "connexion", "http"):
            err.append("lien %s : %s" % ({"casse": "cassé", "telechargement": "à téléchargement forcé", "connexion": "derrière une connexion", "http": "qui renvoie en http"}[v], u))
    nb_tous = len(servis)
    nb_ok = sum(1 for u in servis if etat.get(u, {}).get("verdict") == "ok")
    a_revoir = sorted(u for u in servis if etat.get(u, {}).get("verdict") not in ("ok", "casse", "telechargement", "connexion", "http"))
    if a_revoir and etat:
        ale.append("%d adresse(s) pas encore vérifiée(s) ou à revoir : %s%s" % (len(a_revoir), " · ".join(a_revoir[:3]), " …" if len(a_revoir) > 3 else ""))
    couv = {i for o in res for i in o["cible"].split()}
    notions_ch = {n["id"]: c for c, o in chapitres.items() for n in o.get("notions", [])}
    ch_pourvus = {notions_ch.get(i, i) for i in couv}
    chiffres = {
        "chapitres": len(chapitres), "notions": len(notions_ch), "chapitres avec ressource": len(ch_pourvus & set(chapitres)),
        "liens de cours et d'exercices": len(res), "épreuves": len(eps), "documents d'annales": len(docs),
        "concordances": len(conc), "sources": len(sources), "adresses distinctes": nb_tous, "adresses vérifiées": nb_ok,
    }
    return err, ale, chiffres
