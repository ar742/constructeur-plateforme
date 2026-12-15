"""État des étapes, ce qui manque, courriels types, contrôle hebdomadaire, export."""
import datetime
import re
import zipfile

from . import liens as mod_liens
from .donnees import ETAPES, PROJETS, TABLES, Erreur, Projet, dire, ecrire, ecrire_json, ecrire_tsv, lire_json, slug
from .regles import hote


def maintenant():
    return datetime.datetime.now().isoformat(timespec="minutes")


def nouveau(domaines, banques, nom=None):
    """Crée projets/<nom>/ à partir des deux réponses du formulaire."""
    domaines, banques = " ".join(domaines.split()), " ".join(banques.split())
    if not domaines:
        raise Erreur("Il faut au moins un domaine d'études.")
    ident = slug(nom or domaines, 40)
    d = PROJETS / ident
    n = 2
    while d.exists():
        d = PROJETS / ("%s-%d" % (ident, n))
        n += 1
    (d / "donnees" / "programme").mkdir(parents=True)
    ecrire(d / "depart.txt", "# Point de départ du site (les deux réponses du formulaire)\ndomaines : %s\nbanques ou concours : %s\n" % (domaines, banques or "à proposer"))
    for t, col in TABLES.items():
        ecrire_tsv(d / "donnees" / (t + ".tsv"), col, [])
    ecrire_json(d / "etat.json", {"cree": maintenant(), "etapes": {}, "journal": [{"le": maintenant(), "quoi": "projet créé : %s / %s" % (domaines, banques)}]})
    return Projet(d)


def etape(projet, n, etat, note=""):
    if str(n) not in {str(k) for k, _ in ETAPES}:
        raise Erreur("Étapes : 0 à 10")
    e = projet.etat()
    x = e.setdefault("etapes", {}).setdefault(str(n), {})
    x.setdefault("debut", maintenant())
    if etat == "fait":
        x["fin"] = maintenant()
    x["etat"] = etat
    if note:
        x["note"] = note
    e.setdefault("journal", []).append({"le": maintenant(), "quoi": "étape %s : %s%s" % (n, etat, " — " + note if note else "")})
    projet.ecrire_etat(e)


def montrer(projet):
    e = projet.etat()
    dire("Projet « %s »" % projet.nom)
    d = projet.dossier / "depart.txt"
    if d.exists():
        for x in d.read_text(encoding="utf-8").split("\n")[1:]:
            if x.strip():
                dire("  " + x)
    suite = None
    for n, t in ETAPES:
        x = e.get("etapes", {}).get(str(n), {})
        s = {"fait": "fait", "en-cours": "EN COURS"}.get(x.get("etat"), "à faire")
        if s != "fait" and suite is None:
            suite = n
        dire("  %-9s %2d. %s%s" % (s, n, t, "  — " + x["note"] if x.get("note") else ""))
    dire("Prochaine étape : %s" % ("aucune, le site est complet" if suite is None else suite))


def manques(projet):
    """Chapitres sans ressource, sans annale ; épreuves sans concordance ; pour savoir où chercher ensuite."""
    progs = projet.programmes()
    cib, conc = {}, {}
    for o in projet.table("ressources"):
        if o["etat"] != "retire":
            for c in o["cible"].split():
                cib[c] = cib.get(c, 0) + 1
    for o in projet.table("concordances"):
        conc.setdefault(o["chapitre"], set()).add(o["epreuve"])
    out = []
    for (f, d), p in progs.items():
        out.append("%s · %s" % (f, d))
        for c in p["chapitres"]:
            L = [c["id"]] + [n["id"] for n in c.get("notions", [])]
            nb = sum(cib.get(i, 0) for i in L)
            vides = [n["id"] for n in c.get("notions", []) if not cib.get(n["id"])]
            ep = len(set().union(*[conc.get(i, set()) for i in L]))
            out.append("  %-34s %3d lien(s) %3d épreuve(s)%s" % (c["id"][:34], nb, ep, "   notions sans lien : " + " ".join(vides) if vides and nb else ""))
    avec = {o["epreuve"] for o in projet.table("concordances")}
    reste = [o["id"] for o in projet.table("epreuves") if o["vue"] == "ecrits" and o["id"] not in avec]
    if reste:
        out.append("Épreuves écrites sans concordance (%d) : %s" % (len(reste), " ".join(reste[:40])))
    return "\n".join(out)


MODELE_INFO = """Objet : Référencement de vos pages sur {site}

Bonjour,

{site} est un site gratuit qui recense, par notion du programme et par épreuve, des ressources utiles aux élèves et aux étudiants ({domaines}).

Il renvoie par des liens vers {nb} de vos documents ({hote}), qui restent sur votre site : rien n'est copié ni hébergé, et votre site est cité dans la page « Sources »{adresse}.

Si vous préférez que tout ou partie de ces liens soient retirés, ou si une adresse doit être corrigée, un mot en réponse suffit.

Avec mes remerciements pour ce que vous mettez à la disposition des élèves et des étudiants,

[votre nom]
"""
MODELE_MORT = """Objet : Lien inaccessible sur votre site ({hote})

Bonjour,

Le site {site} renvoie vers un ou plusieurs de vos documents, qui ne s'ouvrent plus depuis le {date} :

{liste}

Pourriez-vous me dire s'ils ont changé d'adresse, ou s'il faut retirer ces liens ?

Cordialement,

[votre nom]
"""
MODELE_RETRAIT = """Objet : Re : retrait de liens

Bonjour,

C'est fait : les liens vers vos documents ont été retirés de {site} le [date], et votre site ne figure plus dans la page « Sources ».

Cordialement,

[votre nom]
"""


def courriels(projet):
    """Écrit des MODÈLES dans courriels/ ; l'outil n'envoie jamais rien."""
    site = projet.site()
    dos = projet.dossier / "courriels"
    adr = " (%s/sources.html)" % site["adresse"].rstrip("/") if site.get("adresse") else ""
    par = {}
    for t in ("ressources", "documents"):
        for o in projet.table(t):
            if o["etat"] != "retire":
                par.setdefault(o["source"], set()).add(o["url"])
    etat, nb = projet.liens(), 0
    for s in projet.table("sources"):
        u = par.get(s["id"], set())
        if not u:
            continue
        a = "À : %s\n" % (s["contact"] or "[adresse de contact à trouver sur %s]" % s["url"])
        if s["type"] in ("professeur", "universite", "autre"):
            ecrire(dos / ("information-%s.txt" % s["id"]), a + MODELE_INFO.format(site=site["nom"], domaines=", ".join(d["nom"].lower() for d in site["domaines"][:6]) + (", etc." if len(site["domaines"]) > 6 else ""), nb=len(u), hote=hote(s["url"]), adresse=adr))
            nb += 1
        morts = sorted(x for x in u if etat.get(x.split("#")[0], {}).get("verdict") == "casse")
        if morts:
            ecrire(dos / ("lien-mort-%s.txt" % s["id"]), a + MODELE_MORT.format(site=site["nom"], hote=hote(s["url"]), date=datetime.date.today().strftime("%d/%m/%Y"), liste="\n".join("- " + x for x in morts)))
            nb += 1
    ecrire(dos / "reponse-a-une-demande-de-retrait.txt", MODELE_RETRAIT.format(site=site["nom"]))
    return nb + 1, dos


def _pages_veille(s):
    """Colonne « veille » : oui (la page de la source), ou des adresses séparées par des espaces ; un + devant une adresse
    surveille toutes les pages du même site vers lesquelles elle renvoie, et pas seulement les PDF."""
    return [s["url"] if x.lower() == "oui" else x for x in s["veille"].split() if x.lower() not in ("non", "-")]


def veille(projet):
    """Nouveaux documents sur les pages surveillées ; le premier passage sert de point de départ."""
    from .lire import _Page
    f = projet.controles / "veille.json"
    avant = lire_json(f, {})
    servis = {o["url"].split("#")[0] for t in ("ressources", "documents") for o in projet.table(t)}
    neuf, apres = [], dict(avant)
    for s in projet.table("sources"):
        for mot in _pages_veille(s):
            u, tout = mot.lstrip("+"), mot.startswith("+")
            code, t, final, corps = mod_liens.ouvrir(u, "GET", None, 40)
            if code != 200:
                code, t, final, corps = mod_liens.ouvrir_curl(u, 3000000)
            if code not in (200, 206):
                neuf.append((s["id"], u, "page de veille illisible (%s)" % (code or t.get("erreur"))))
                continue
            p = _Page(final or u)
            try:
                p.feed(corps.decode("utf-8", "replace"))
            except Exception:
                continue
            docs = sorted({x[0].split("#")[0] for x in p.liens if re.search(r"\.pdf($|\?)", x[0], re.I) or tout and hote(x[0]) == hote(u)})
            if u in avant:
                neuf += [(s["id"], x, "nouveau document" if ".pdf" in x.lower() else "nouvelle page") for x in docs if x not in avant[u] and x not in servis]
            apres[u] = docs
    ecrire_json(f, apres)
    return neuf, sum(len(_pages_veille(s)) for s in projet.table("sources"))


def hebdo(projet):
    from .regles import verifier
    L = mod_liens.controler(projet, tout=True)
    neuf, nbv = veille(projet)
    err, ale, ch = verifier(projet)
    jour = datetime.date.today().isoformat()
    r = ["# Contrôle hebdomadaire — %s — %s" % (projet.site()["nom"], jour), "", "| Contrôle | Résultat |", "|---|---|",
         "| Liens contrôlés | %d en %d s |" % (L["total"], L["secondes"]), "| Verdicts | %s |" % ", ".join("%s %d" % (k, v) for k, v in sorted(L["compte"].items())),
         "| Pages surveillées | %d |" % nbv, "| Nouveaux documents repérés | %d |" % sum(1 for x in neuf if x[2].startswith("nouve")),
         "| Règles enfreintes | %d |" % len(err), ""]
    if L["ennuis"]:
        r += ["## Liens à revoir", "", "| Verdict | Adresse | Où |", "|---|---|---|"] + ["| %s%s | %s | %s |" % (x["verdict"], " (%s)" % x["code"] if x.get("code") else "", u, ", ".join(ou[:3])) for u, x, ou in L["ennuis"]] + [""]
    if neuf:
        r += ["## Nouveautés des pages surveillées", ""] + ["- %s : %s — %s" % x for x in neuf] + [""]
    if err:
        r += ["## Règles enfreintes", ""] + ["- " + x for x in err] + [""]
    r += ["## Que faire", "", "Avec Claude : ouvrir ce dossier dans Claude Code et taper `/plateforme hebdo` ; les liens cassés sont remplacés ou retirés, les nouveautés lues et classées, le site engendré de nouveau.", "Sans Claude : ouvrir DEMARRER, puis « Questionnaire », écrans « Liens », « Recherche » et « Export »."]
    f = projet.controles / ("hebdo-%s.md" % jour)
    ecrire(f, "\n".join(r) + "\n")
    return f, L, neuf, err


def exporter(projet):
    d = projet.dossier / "export"
    d.mkdir(exist_ok=True)
    f = d / ("%s-%s.zip" % (slug(projet.site()["nom"]), datetime.date.today().isoformat()))
    with zipfile.ZipFile(f, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for x in sorted(projet.sortie.rglob("*")):
            if x.is_file():
                z.write(x, x.relative_to(projet.sortie).as_posix())
    return f
