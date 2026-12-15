"""État des lieux d'un domaine d'études, sans intelligence artificielle : étudiants, formations, établissements, débouchés, sites.

Deux sortes de domaines : les disciplines de l'université (code du ministère, en chiffres) et les diplômes préparés au collège, au lycée
ou en apprentissage (brevet, CAP, bac, BTS : code en lettres). Les chiffres publics n'existent que pour les premières.

Chiffres : données ouvertes du ministère de l'Enseignement supérieur (data.enseignementsup-recherche.gouv.fr, licence ouverte).
Seuls les numéros de discipline partent vers ce service. Vocabulaire des matières : Wikipédia (licence CC BY-SA), à qui seul
le nom des matières est envoyé. Rien d'autre ne sort : ni le nom du projet, ni celui de l'utilisateur.
Concours et institutions : listes fournies avec l'outil (catalogue/*.tsv).
"""
import collections
import concurrent.futures as cf
import datetime
import hashlib
import json
import math
import re
import time
import urllib.parse
import urllib.request

from .classer import VIDES, sans_accents
from .donnees import OUTIL, PROJETS, Erreur, ecrire_json, lire_json, lire_tsv
from .liens import OUVREUR, ouvrir, ouvrir_curl
from .regles import hote

API = "https://data.enseignementsup-recherche.gouv.fr/api/explore/v2.1/catalog/datasets/"
SOURCE = "data.enseignementsup-recherche.gouv.fr"
JEUX = {"effectifs": "fr-esr-sise-effectifs-d-etudiants-inscrits-esr-public", "etablissements": "fr-esr-principaux-etablissements-enseignement-superieur", "masters": "fr-esr-mon_master",
        "insertion": "fr-esr-insersup", "intitules": "fr-esr-tmm-donnees-du-portail-dinformation-trouver-mon-master-mentions-de-master"}
NB_SITES = 50
# part de chaque critère dans le classement des établissements
POIDS = {"equilibre": (.45, .45, .10), "etudiants": (1, 0, 0), "candidats": (0, 1, 0), "emploi": (0, 0, 1)}


# ── listes fournies avec l'outil ──
def _liste(nom, colonnes):
    f = OUTIL / "catalogue" / nom
    return [o for o in lire_tsv(f, colonnes)] if f.exists() else []


def disciplines():
    return _liste("disciplines.tsv", ["code", "nom", "mots", "hors"])


def chiffres_publics(secteurs):
    """Les seuls secteurs que le service du ministère connaît : ceux dont le code est un numéro."""
    return [c for c in secteurs or [] if c.isdigit()]


def concours(secteurs):
    return [o for o in _liste("concours.tsv", ["secteurs", "nom", "site", "rang", "metier", "mots", "annales", "retenir"]) if set(o["secteurs"].split()) & set(secteurs)]


def hotes(url):
    """Autres adresses où ce site dépose ses documents, quand le catalogue les connaît."""
    return next((o["hotes"].split() for o in _liste("sites.tsv", ["secteurs", "nom", "url", "type", "importance", "nature", "hotes"]) if o["url"] == url), [])


def annales(nom):
    """Documents officiels isolés d'un concours, relevés à la main (ni page ni liste ne les rassemble)."""
    return [o for o in _liste("annales.tsv", ["concours", "titre", "annee", "nature", "url"]) if o["concours"] == nom]


def matieres(secteurs):
    """→ [(nom, mots clés, code)] : les matières enseignées dans ces disciplines, celles de la première d'abord"""
    L = _liste("matieres.tsv", ["code", "nom", "mots"])
    return [(o["nom"], o["mots"], c) for c in secteurs for o in L if o["code"] == c]


def institutions(secteurs):
    return [o for o in _liste("sites.tsv", ["secteurs", "nom", "url", "type", "importance", "nature", "hotes"]) if o["secteurs"] == "*" or set(o["secteurs"].split()) & set(secteurs)]


NIVEAU = re.compile(r"(bac|baccalaureat) *\+ *\d*|post-?bac|(apres|niveau) (le |un )?(bac|baccalaureat|bts|cap)(?![a-z])")
SUPERIEUR = re.compile(r"(?<![a-z])(licence|master|doctorat|l[123]|m[12]|prepas?|cpge|khagne|agregation|capes|caplp|universite|grandes? ecoles?|ecoles? d)(?![a-z])")


def reconnaitre(texte):
    """→ [(code, nom, note)] : les disciplines et diplômes qui ressemblent à ce que l'utilisateur a écrit, les plus nets d'abord"""
    t = sans_accents(texte)
    superieur = bool(SUPERIEUR.search(t))
    t = " " + re.sub(r"[^a-z0-9]+", " ", NIVEAU.sub(" ", t)) + " "      # « bac +3 », « après le bac » : un niveau, pas un diplôme
    out = []
    for o in disciplines():
        n = 0
        for m in o["mots"].split():
            m = m.replace("-", " ")
            if re.search(r" %s" % re.escape(m) + (r"s? " if len(m) < 5 else r""), t):
                n += 3 if " " in m else 2 if t.find(" " + m) < 25 else 1
        if sans_accents(o["nom"]).split(",")[0] in t:
            n += 2
        if n:
            out.append((o["code"], o["nom"], n))
    out.sort(key=lambda x: -x[2])
    diplomes = [] if superieur else [x for x in out if not x[0].isdigit()]      # « CAP du bâtiment » : le diplôme l'emporte sur la discipline
    if any(x[0] == "BACPRO" for x in diplomes):      # « bac pro » contient « bac »
        diplomes = [x for x in diplomes if x[0] != "BAC"]
    out = diplomes or [x for x in out if x[0].isdigit()] or out
    return [x for x in out if x[2] >= out[0][2] * .5][:6] if out else []


# ── données publiques ──
def demander(jeu, tout=False, **k):
    """Interroge le service du ministère ; la réponse est gardée 30 jours."""
    k.setdefault("limit", 2000 if "group_by" in k else 100)      # les regroupements viennent d'un bloc, les listes par pages de 100
    u = API + JEUX[jeu] + "/records?" + urllib.parse.urlencode(sorted(k.items()))
    suite = lambda r: r + demander(jeu, True, **dict(k, offset=k.get("offset", 0) + k["limit"])) if tout and len(r) == k["limit"] and k.get("offset", 0) < 900 else r
    f = PROJETS / ".cache" / "public" / (hashlib.md5(u.encode()).hexdigest() + ".json")
    if f.exists() and time.time() - f.stat().st_mtime < 30 * 86400:
        return suite(lire_json(f, {})["results"])
    for essai in (ouvrir, ouvrir_curl):
        try:
            code, _, _, corps = essai(u, octets=None)
            d = json.loads(corps)
        except Exception:
            continue
        if "results" in d:
            f.parent.mkdir(parents=True, exist_ok=True)
            ecrire_json(f, d)
            return suite(d["results"])
    raise Erreur("Le service de données publiques ne répond pas (%s)." % SOURCE)


def nombre(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return 0.0


def ou(champ, valeurs):
    return "(" + " or ".join('%s="%s"' % (champ, v) for v in valeurs) + ")"


def etablissements(secteurs):
    """→ {identifiant: {nom, url, nature, etudiants, candidats, places, emploi, sortants}}, année"""
    S = ou("sect_disciplinaire", secteurs)
    annee = max(x["annee"] for x in demander("effectifs", select="annee", group_by="annee", where=S))
    annee = annee if isinstance(annee, str) else str(annee)
    E = {}
    # 1. étudiants inscrits dans la discipline
    for x in demander("effectifs", True, select="etablissement_id_paysage_actuel as i,etablissement_actuel_lib as nom,sum(effectif) as n", where='annee="%s" and %s' % (annee, S), group_by="etablissement_id_paysage_actuel,etablissement_actuel_lib", order_by="n desc"):
        if x["i"] and x["n"]:
            E[x["i"]] = {"nom": x["nom"], "etudiants": int(x["n"])}
    # 2. adresses des sites
    par_uai = {}
    for x in demander("etablissements", True, select="uo_lib,url,uai,etablissement_id_paysage,type_d_etablissement,secteur_d_etablissement", order_by="etablissement_id_paysage"):
        i = x["etablissement_id_paysage"]
        for u in x["uai"] if isinstance(x["uai"], list) else [x["uai"]]:
            par_uai[u] = i
        if i in E:
            t = x["type_d_etablissement"] or [""]
            E[i].update(url=(x["url"] or "").replace("http://", "https://"), nature=(t if isinstance(t, str) else t[0]) + (" (privé)" if x["secteur_d_etablissement"] == "privé" else ""))
        elif i:
            E[i] = {"nom": x["uo_lib"], "etudiants": 0, "url": (x["url"] or "").replace("http://", "https://"), "nature": "Établissement privé" if x["secteur_d_etablissement"] == "privé" else "École"}
    # 3. candidatures en master : l'attrait de l'établissement
    session = max(x["session"] for x in demander("masters", select="session", group_by="session"))
    for x in demander("masters", True, select="eta_uai,eta_nom,sum(n_can_pp) as c,sum(col) as p", where='session="%s" and %s' % (session, ou("secteur_disci", secteurs)), group_by="eta_uai,eta_nom", order_by="c desc"):
        i = par_uai.get(x["eta_uai"])
        if i in E:
            E[i]["candidats"], E[i]["places"] = E[i].get("candidats", 0) + int(nombre(x["c"])), E[i].get("places", 0) + int(nombre(x["p"]))
    # 4. emploi à 30 mois, moyenne pondérée par le nombre de sortants
    try:
        base = 'type_diplome_long="Master LMD" and obtention_diplome="ensemble" and genre="ensemble" and nationalite="ensemble" and regime_inscription="ensemble" and ' + ou("sectdis", secteurs)
        jeu = max(x["date_jeu"] for x in demander("insertion", select="date_jeu", group_by="date_jeu", where=ou("sectdis", secteurs)))
        tot = collections.defaultdict(lambda: [0, 0])
        for x in demander("insertion", True, select="id_paysage_actuel as i,nb_sortants_30 as n,tx_sortants_en_emploi_sal_fr_30 as t,libelle_diplome as l", group_by="id_paysage_actuel,nb_sortants_30,tx_sortants_en_emploi_sal_fr_30,libelle_diplome", where=base + ' and date_jeu="%s" and tx_sortants_en_emploi_sal_fr_30 is not null and tx_sortants_en_emploi_sal_fr_30!="nd"' % jeu):
            if nombre(x["t"]) and nombre(x["n"]):
                tot[x["i"]][0] += nombre(x["n"]) * nombre(x["t"])
                tot[x["i"]][1] += nombre(x["n"])
        for i, (s, n) in tot.items():
            if i in E and n >= 30:
                E[i]["emploi"] = round(s / n, 1)
    except Erreur:
        pass
    return {i: x for i, x in E.items() if x.get("etudiants") or x.get("candidats")}, annee, session


def classer_etablissements(E, tri="equilibre"):
    """Note de 0 à 100 ; un critère sans donnée est remplacé par la moyenne des autres."""
    a, b, c = POIDS.get(tri) or POIDS["equilibre"]
    mx = {k: max((x.get(k) or 0 for x in E.values()), default=0) or 1 for k in ("etudiants", "candidats")}
    pression = {i: x["candidats"] / x["places"] for i, x in E.items() if x.get("places") and x.get("candidats")}
    mp, emp = max(pression.values(), default=1), [x["emploi"] for x in E.values() if x.get("emploi")]
    lo, hi = min(emp, default=0), max(emp, default=1)
    for i, x in E.items():
        n = [(a, math.sqrt(x.get("etudiants", 0) / mx["etudiants"])),
             (b, .75 * math.sqrt(x["candidats"] / mx["candidats"]) + .25 * pression.get(i, 0) / mp) if x.get("candidats") else (b, 0) if pression else None,
             (c, (x["emploi"] - lo) / (hi - lo or 1)) if x.get("emploi") else None]
        n = [y for y in n if y]
        p = sum(y[0] for y in n)
        x["note"] = round(100 * sum(w * y for w, y in n) / p, 1) if p else 0
        x["pression"] = round(pression.get(i, 0), 1)
    return sorted(E.values(), key=lambda x: -x["note"])


def accents(t):
    for a, b in (("economi", "économi"), ("marche ", "marché "), ("activites", "activités"), ("societe", "société"), ("etude", "étude"), ("theor", "théor"), ("theat", "théât"), ("cinema ", "cinéma "), ("geograph", "géograph"), ("litterature", "littérature"), ("metier", "métier"), ("sante", "santé"), ("education", "éducation"), ("mecani", "mécani"), ("electr", "électr"), ("numeri", "numéri"), ("securite", "sécurité"), ("developpement", "développement")):
        t = re.sub(r"\b%s" % a, lambda m: b, t)
        t = re.sub(r"\b%s" % a.capitalize(), lambda m: b.capitalize(), t)
    return t


def formations(secteurs, session, brut=False):
    """Les mentions de master du domaine, les plus demandées d'abord, avec leurs accents."""
    propre = {}
    try:
        an = max(x["annee"] for x in demander("intitules", select="annee", group_by="annee"))
        codes = [x["inm"] for x in demander("masters", True, select="inm", where='session="%s" and %s' % (session, ou("secteur_disci", secteurs)), group_by="inm")]
        for k in range(0, len(codes), 40):
            for x in demander("intitules", True, select="for_inm,for_intitule", where='annee="%s" and %s' % (an, ou("for_inm", codes[k:k + 40])), group_by="for_inm,for_intitule"):
                propre[x["for_inm"]] = x["for_intitule"]
    except (Erreur, ValueError):
        pass
    out, vus = [], {}
    for x in demander("masters", True, select="inm,mention,sum(n_can_pp) as c,sum(col) as p,count(*) as n", where='session="%s" and %s' % (session, ou("secteur_disci", secteurs)), group_by="inm,mention", order_by="c desc"):
        nom = " ".join((propre.get(x["inm"]) or x["mention"]).split())
        nom = accents(nom.capitalize() if nom.isupper() else nom)
        k = sans_accents(nom)
        if brut:
            out.append({"inm": x["inm"], "nom": nom})
            continue
        if k in vus:
            for a, b in (("candidats", "c"), ("places", "p"), ("nb", "n")):
                vus[k][a] += int(nombre(x[b]))
            continue
        vus[k] = {"nom": nom, "candidats": int(nombre(x["c"])), "places": int(nombre(x["p"])), "nb": int(nombre(x["n"]))}
        out.append(vus[k])
    return out


def vocabulaire(secteurs, session):
    """{mention de master : mots des parcours qu'elle contient} — aide à reconnaître les documents d'une matière sans programme détaillé"""
    secteurs = chiffres_publics(secteurs)
    if not secteurs or not session:
        return {}
    propre = {x["inm"]: x["nom"] for x in _mentions(secteurs, session)}
    sacs = collections.defaultdict(collections.Counter)
    for x in demander("masters", True, select="inm,parcours", where='session="%s" and %s' % (session, ou("secteur_disci", secteurs)), group_by="inm,parcours"):
        for m in set(re.findall(r"[A-Za-zÀ-ÿœ]{5,}", x["parcours"] or "")):
            m = m.lower()
            if not re.match(r"(parcours|master|mention|annee|année|option|recherche|professionnel|alternance|initial|formation|international|spécial|commun|droit$|études?$|sciences?$|autres?$)", m):
                sacs[propre.get(x["inm"], "")][m] += 1
    tous = collections.Counter(m for c in sacs.values() for m in c)
    return {k: " ".join(m for m, n in c.most_common(60) if tous[m] <= max(2, len(sacs) / 3))[:400] for k, c in sacs.items() if k}


WIKI = "https://fr.wikipedia.org/w/api.php?"
REFERENCE = ["Science", "Université", "France", "Culture"]      # articles témoins : leurs mots ne distinguent aucune matière


def _wiki(nom):
    """Le texte des articles de Wikipédia les plus proches d'un nom de matière ; « » si le service ne répond pas."""
    u = WIKI + urllib.parse.urlencode({"action": "query", "format": "json", "generator": "search", "gsrsearch": nom, "gsrlimit": 5, "prop": "revisions", "rvprop": "content", "rvslots": "main"})
    f = PROJETS / ".cache" / "public" / (hashlib.md5(u.encode()).hexdigest() + ".json")
    d = lire_json(f, {}) if f.exists() and time.time() - f.stat().st_mtime < 90 * 86400 else {}
    for essai in range(3):
        if d:
            break
        try:
            req = urllib.request.Request(u, headers={"User-Agent": "constructeur-plateforme/1.0 (outil local, quelques requetes)"})
            with OUVREUR.open(req, timeout=25) as r:
                d = json.loads(r.read())["query"]
            f.parent.mkdir(parents=True, exist_ok=True)
            ecrire_json(f, d)
            time.sleep(.4)
        except Exception:      # trop de demandes : on attend
            time.sleep(4 + 6 * essai)
    P = [(x.get("index", 9), x["title"], x["revisions"][0]["slots"]["main"].get("*", "")) for x in d.get("pages", {}).values() if x.get("revisions")]
    P = sorted(x for x in P if not re.match(r"(liste|revue|code|prix|musee|chronologie) ", sans_accents(x[1])) and "(" not in x[1])
    meme = lambda x: {m[:6] for m in re.findall(r"[a-z]{4,}", sans_accents(x))}
    P = [x for x in P if meme(nom) and meme(nom) == meme(x[1])][:1]      # l'article doit porter le nom de la matière : sinon, rien
    out = " ".join(x[2][:60000] for x in P)
    for _ in range(3):
        out = re.sub(r"(?s)\{\{[^{}]*\}\}|<ref[^>]*>.*?</ref>|<!--.*?-->", " ", out)
    out = re.sub(r"\[\[([^\]|]*\|)?([^\]|]*)\]\]", r"\2", out)
    return re.sub(r"https?://\S+|<[^>]+>|\b\w+=\S*|==+ ?(voir aussi|bibliographie|notes|liens externes)[^=]*==+", " ", out, flags=re.I)


def lexique(noms, nb=40):
    """{matière : ses mots les plus caractéristiques} — tirés de Wikipédia ; n'envoie que le nom des matières."""
    noms = list(noms)
    textes = [_wiki(x) for x in noms + REFERENCE]
    sacs = []
    for t in textes:
        L = [m for m in re.findall(r"[a-zà-ÿœ]{4,}", t.lower()) if sans_accents(m) not in VIDES]
        sacs.append(collections.Counter(L + [a + " " + b for a, b in zip(L, L[1:])]))
    df = collections.Counter(m for c in sacs for m in c)
    out = {}
    for nom, c in zip(noms, sacs):
        total = sum(c.values()) or 1
        L = sorted((m for m, n in c.items() if n >= 3 and df[m] <= max(1, len(sacs) / 4)), key=lambda m: -c[m] / total * math.log(1 + len(sacs) / df[m]))
        vus, ret = set(), []
        for m in L:      # une seule forme par mot : « colonie », « colonies »
            r = " ".join(x[:6] for x in sans_accents(m).split())
            if r not in vus:
                vus.add(r)
                ret.append(m)
            if len(ret) >= nb:
                break
        out[nom] = " ".join(ret)
    return out


def _mentions(secteurs, session):
    return [{"inm": x["inm"], "nom": sans_accents(x["nom"])} for x in formations(secteurs, session, True)]


def faire(texte, secteurs=None, suivi=lambda t: None):
    """L'état des lieux complet → dict (enregistré par l'appelant)"""
    rec = reconnaitre(texte)
    if secteurs is None:
        secteurs = [c for c, _, n in rec if n >= rec[0][2] * (.8 if rec[0][2] >= 5 else .5)][:3] if rec else []
    noms = {o["code"]: o["nom"] for o in disciplines()}
    A = {"le": datetime.date.today().isoformat(), "texte": texte, "secteurs": secteurs, "possibles": [c for c, _, _ in rec], "etablissements": [], "formations": [], "erreur": ""}
    A["noms"] = {c: noms.get(c, c) for c in secteurs}
    chiffres = chiffres_publics(secteurs)
    if not chiffres:      # brevet, CAP, bac, BTS ou domaine libre : pas de chiffres publics, le reste suit
        return A
    secteurs = chiffres
    suivi("Étudiants et établissements")
    try:
        E, annee, session = etablissements(secteurs)
        A["annee"], A["session"] = annee, session
        A["etablissements"] = classer_etablissements(E)
        suivi("Formations et débouchés")
        A["formations"] = formations(secteurs, session)
        S = ou("sect_disciplinaire", secteurs)
        A["cursus"] = {x["l"] or "Autre": int(x["n"]) for x in demander("effectifs", select="cursus_lmd_lib as l,sum(effectif) as n", where='annee="%s" and %s' % (annee, S), group_by="cursus_lmd_lib", order_by="n desc")}
        A["evolution"] = sorted((str(x["annee"]), int(x["n"])) for x in demander("effectifs", select="annee,sum(effectif) as n", where=S, group_by="annee"))[-6:]
    except Erreur as e:
        A["erreur"] = str(e)
    except (KeyError, ValueError, TypeError) as e:
        A["erreur"] = "Les données publiques ont changé de forme (%s) : l'état des lieux est incomplet." % type(e).__name__
    return A


def sites(A, sources=(), tri="equilibre", nb=NB_SITES, siens=()):
    """Les sites à explorer, du plus important au moins important : établissements, institutions, sites de cours déjà vérifiés."""
    L, vus = [], {}

    def met(nom, url, typ, nature, note, **k):
        h = hote(url or "")
        if not h or not url.startswith("https://"):
            return
        if h in vus:      # déjà là, souvent avec une page de départ plus précise : on garde la meilleure note
            x = vus[h]
            if note > x["note"]:
                x.update(note=note, nature=nature)
            if k.get("chiffres"):
                x.setdefault("chiffres", k["chiffres"])
            return
        vus[h] = dict(nom=nom, url=url, type=typ, nature=nature, note=note, **k)
        L.append(vus[h])
    for o in sources:
        met(o["nom"], o["url"], o["type"], {"officiel": "Concours, annales", "universite": "Université : cours en ligne", "professeur": "Cours d'un enseignant", "video": "Vidéos"}.get(o["type"], "Site de cours"), o.get("note", 62), ident=o.get("id", ""))
    for o in institutions(A["secteurs"]):
        met(o["nom"], o["url"], o["type"], o["nature"], nombre(o["importance"]))
    rangs = classer_etablissements({i: x for i, x in enumerate(A["etablissements"])}, tri)
    for x in rangs:
        met(x["nom"], x.get("url"), "universite", x.get("nature") or "Université", x["note"], chiffres=x)
    L.sort(key=lambda x: -x["note"])
    L = L[:nb]
    vus = {hote(x["url"]): x for x in L}
    for o in siens:      # les sites ajoutés par l'utilisateur ne disparaissent jamais de la liste
        met(o["nom"], o["url"], o["type"], "Ajouté par vous", 0, ident=o["id"])
    return L
