"""Le tri automatique : ranger d'office ce qui est net, écarter ce qui est trop faible, ne poser de question que sur le reste.

Mesuré sur 220 documents déjà classés (prépa ECG) : parmi ceux que l'outil range d'office, 82 à 97 % vont au bon chapitre.
Tout se défait : « à revoir » ou « retirer » sur l'écran, ou « annuler le tri ».
"""
import collections
import concurrent.futures as cf
import datetime
import re
import urllib.parse

from . import liens as mod_liens
from .affichage import en_pdf
from .classer import Classeur, Matieres, epreuve_devinee, mots, nature_devinee, sans_accents
from .donnees import VERROU, ecrire_json, lire_json, slug
from .regles import hote

NET, FAIBLE = 9, 5             # note à partir de laquelle on range d'office ; note sous laquelle on écarte
NET_LARGE = 12                 # même chose pour un site généraliste (université, institution, presse) : plus exigeant
ECART, ECART_MATIERE = 1.5, 1.35     # avance du premier chapitre sur le suivant ; de la première matière sur la suivante
NET_SEUL, ECART_SEUL = 4.2, 2     # document court, sur un site de cours : note plus basse, mais deux fois celle du chapitre suivant
QUESTIONS = 25                # au plus, par écran
CHAPITRE = 1.3                # avance du premier chapitre sur le suivant, dans une même matière ; en dessous, le document vaut pour toute la matière
SEUL = 15                     # note exigée quand le titre ne porte aucun mot de la matière
MEME_PAGE = re.compile(r"[^a-z0-9]+")

# Types de documents : (clé, nom, abréviation, couleur, mots du titre ou de l'adresse)
TYPES = [
    ("video", "Vidéos", "", "violet", r"youtu|vimeo|dailymotion|/videos?(/|-|$)|\bvideos?\b"),
    ("qcm", "QCM", "", "rouge", r"\bqcm\b|\bquiz"),
    ("sujet", "Sujets d'examen", "Sujets", "bleu", r"sujets? d.?examen|annales?\b|\bpartiels?\b|galop|sujets? de (td|partiel)|session (de )?(janvier|mai|juin|septembre)"),
    ("tp", "Travaux pratiques", "TP", "petrole", r"\btp ?\d*\b|travaux pratiques"),
    ("exo", "Exercices et entraînements", "Exercices", "green", r"\btd ?\d*\b|travaux diriges|exercice|\bexos?\b|corrig|cas pratique|dissertation|diss?ertation|commentaire (d.arret|compose|de texte)|fiche d.arret|entrainement|explication de texte"),
    ("fiche", "Fiches", "", "green", r"\bfiches?\b|resume|synthese|memo\b|l.essentiel|aide.memoire|schema|carte mentale|glossaire|lexique"),
    ("texte", "Textes et œuvres", "Textes", "petrole", r"\btextes?\b|extraits?|anthologie|oeuvres?\b"),
    ("article", "Articles et études", "Articles", "gold", r"article|chronique|dossier|revue|etude|actualite|note|avis|rapport|reforme|projet de loi|arret|jurisprudence|\bc(e|iv|ass|om|rim|jue|edh|onst)\b[^a-z]|decision|commentaire|billet|tribune|entretien|interview|colloque"),
    ("cours", "Cours", "", "accent", r"cours\b|lecon|chapitre|polycopie|manuel|introduction|polycop"),
]
REVUES = re.compile(r"actu|revue|journal|dalloz|lextenso|cairn|persee|openedition|hypotheses|fondation|vie-publique|insee|rapport", re.I)
# une page qui présente une formation, un service, un événement : jamais un cours
PRESENTATION = re.compile(r"modalites? (de|d.)(candidature|admission|inscription)|conditions? d.(admission|acces)|capacite d.accueil|droits d.inscription|debouches|poursuites? d.etudes|responsables? (de la|du) (formation|diplome|master|licence|parcours)|"
                          r"candidater|frais de scolarite|rythme de l.alternance|\bects\b|credits? ects|portes? ouvertes|contact(s)? (scolarite|administratif)|secretariat|fiche rncp|\brncp\b|taux d.insertion|stage obligatoire|offre de formation|equipe pedagogique|appel a (communications?|candidatures?|projets?)|"
                          r"soutenance de these|journees? d.etudes?|inscription (gratuite|obligatoire|en ligne)|organise par|reserver|s.inscrire", re.I)
PRESENTATION_URL = re.compile(r"/(formations?|diplomes?|masters?|licences?|doctorat|ecoles?-doctorales?|candidat\w*|inscri\w*|admission\w*|agenda|evenements?|recrutement|annuaire|vie-etudiante|international|campus|services?|laboratoires?|recherche/equipes|offre-de-formation|nos-formations|catalogue)(/|-|$|\.)|/(master|licence|bachelor|diplome-universitaire|du|m1|m2|l3|l2|l1)-", re.I)

# papiers administratifs, actualités de la vie d'un établissement, catalogues : jamais un cours, jamais une annale
ADMIN_DOC = re.compile(r"deliberation|proces.verbal|reglements? (interieur|des)|portant (designation|approbation|nomination)|\bnommee?s?\b|elections? (des|du|au|partielle)|^arrete n|^graduate school|ouvre une classe|vice.president|marches.publics|\brgpd\b|donnees a caractere personnel|referens|plaquette|brochure|catalogue|recrut|offre d.emploi|appels? (a|de) |"
                       r"webinai?re?|webinar|webformation|rendez.vous|resultats? d|presentation (des?|du) |\bmetiers? (de|des|d.)|^devenir |comment devenir|discours|charte (du )?(handicap|informatique)|index.{0,4}egalite|attendus|biblio|colloque|parcoursup|cnb ?decret|\barrete (du|portant)|chiffres cles|affaires.en.instances?|^decision (n|portant)|recherche juridique par|newsletter|inaugur|allocution|"
                       r"anniversaire|premiere pierre|ceremonie|\bprix \w|laureat|partenariat|partenaire|\bstage\b|portrait|retour sur|\ba l.honneur|rapport (social|d.?.?activite|annuel|moral)|\b(ra|rapport)[ _-]diversite|\bactivite (vdef|light)|\b(rsu|ra)[ _]20|convention (de|d.|communication)|vademecum|compte rendu de|egapa|\bcnb (rp|re|ri|cvt|rapport)|"
                       r"\bcnb-?(rp|re|ri|cvt)|annuaire|questionnaire|formulaire de|inscription|calendrier|courrier|\bconcours et prepas|les concours accessibles|temoignage|revient sur|mentions legales|presse\b.*communique", re.I)
PAGE_MORTE = re.compile(r"/(taxonomy|index-juridique|tags?|mots?-cles?|auteurs?|author)/|/(actualites?|toutes-les-actualites|agenda|evenements?|forums-evenements|vie-etudiante|marches-publics|donnees-personnelles|organisation-et-fonctionnement)(/|-|$)", re.I)
# ce qui, sur le site d'une université, annonce un vrai document d'enseignement
ENSEIGNE = re.compile(r"\bcours\b|lecons?\b|\btd\b|\btp\b|travaux diriges|exercice|corrige|polycop|\bfiches?\b|annales?\b|methodolog|memento|manuel|\bqcm\b|dissertation|commentaire d|cas pratique|diaporama|supports? de|\bmooc\b|ressources? (pedagogique|numerique|en ligne)|bibliographie|glossaire|introduction a", re.I)
PRESSE = re.compile(r"editeur|revue|portail|actualite|fondation|centre de recherche|analyses", re.I)
INSTITUTION = re.compile(r"institution|^etat|musee|ministere|academie|recherche|bnf", re.I)
ECOLE = re.compile(r"grande ecole|^ecole|formation|preparation|concours", re.I)


def presentation(url, titre, texte):
    """La page vante-t-elle une formation, plutôt que de l'enseigner ?"""
    t = sans_accents(titre)
    if re.match(r"(master|licence|bachelor|diplome|d\.?u\.?|certificat|parcours|formation|universite|faculte|ufr|departement|doctorat|these|soutenance|colloque|seminaire|conference|journee|appel)\b", t) and not re.search(r"cours de|fiche", t):
        return True
    n = len({m.group(0)[:9] for m in PRESENTATION.finditer(sans_accents(texte))})
    return n >= 3 or n >= 1 and bool(PRESENTATION_URL.search(urllib.parse.urlsplit(url).path))


def type_de(url, titre, texte="", source="", genre="cours"):
    """Clé du type de document. genre : nature du site d'où il vient"""
    t = sans_accents(urllib.parse.unquote(url) + " " + titre)
    ti = sans_accents(titre)
    if genre in ("presse", "institution"):      # là, tout est article, sauf ce qui se dit autre chose
        return next((c for c, rx in (("video", r"youtu|/videos?/"), ("qcm", r"\bqcm\b|\bquiz"), ("sujet", r"annales\b|sujets? d.examen"), ("fiche", r"\bfiches?\b|^l.essentiel"), ("cours", r"^cours\b|\blecon \d")) if re.search(rx, t if c == "video" else ti)), "article")
    for cle, _, _, _, rx in TYPES:
        if cle == "article":
            if REVUES.search(source) and not re.search(r"\bcours\b|\bfiche", ti):
                return cle
            if re.search(rx, ti) and not re.search(r"\bcours\b", ti):
                return cle
        elif re.search(rx, ti if cle in ("cours", "texte") else t):
            return cle
    return "cours"


EQUIVALENTS = {"exo": r"exo|exerc|td|entrain", "fiche": r"fiche|resume", "article": r"articl|revue|etude", "sujet": r"sujet|annale|examen", "cours": r"cours|lecon", "video": r"video", "qcm": r"qcm|quiz", "tp": r"\btp|pratiques", "texte": r"texte|oeuvre"}


def assurer_types(projet, cles):
    """Fait correspondre chaque type rencontré à un type du site ; ajoute au plan ceux qui manquent. → {clé: identifiant}"""
    site, out, neuf = projet.site(), {}, False
    L = site["types_ressources"]
    for cle in cles:
        x = next((t for t in L if re.search(EQUIVALENTS[cle], sans_accents(t["id"] + " " + t["nom"]))), None)
        if not x:
            d = next(y for y in TYPES if y[0] == cle)
            x = {"id": cle, "nom": d[1], "couleur": d[3]}
            if d[2]:
                x["court"] = d[2]
            L.append(x)
            neuf = True
        out[cle] = x["id"]
    if neuf:
        s = lire_json(projet.donnees / "site.json")
        s["types_ressources"] = L
        ecrire_json(projet.donnees / "site.json", s)
    return out


def entier(dom):
    """Identifiant du chapitre « Toute la matière »."""
    return "tout-" + dom.lower()


def assurer_entiers(projet, cibles):
    """Ajoute au programme le chapitre « Toute la matière » là où un document en a besoin : un cours complet ne tient dans aucun chapitre."""
    for f in (projet.donnees / "programme").glob("*--*.json"):
        v, i = lire_json(f), entier(f.stem.split("--", 1)[1])
        if i in cibles and v.get("chapitres") and all(c["id"] != i for c in v["chapitres"]):
            v["chapitres"].insert(0, {"id": i, "num": "", "titre": "Toute la matière", "notions": [], "general": True})
            ecrire_json(f, v)


class Trieur:
    def __init__(self, projet):
        self.p, self.site, self.cl = projet, projet.site(), Classeur(projet)
        seuls = lambda t: {m for m in mots(t) if " " not in m}
        self.seuls = seuls
        n = max(1, len(self.cl.profil))
        self.rare = __import__("math").log(1 + n / max(1, n // 12 + 1))      # mot propre à un chapitre sur douze, au plus
        self.noms = {d["id"]: seuls(d["nom"]) for d in self.site["domaines"]}
        self.titres = {c: [w for w in [seuls(t)] + [seuls(n) for _, n, _ in self.cl.notions.get(c, [])] if len(w) >= 2] for c, t in self.cl.titre.items()}
        self.mat = Matieres(self.site)
        self.sources = {o["id"]: o for o in projet.table("sources")}
        from .audit import _liste
        L = _liste("sites.tsv", ["secteurs", "nom", "url", "type", "importance", "nature", "hotes"])
        nat = {hote(o["url"]): sans_accents(o["nature"]) for o in L}
        propres = {hote(o["url"]) for o in L if o["secteurs"] != "*" and len(o["secteurs"].split()) <= 2 and o["type"] != "universite"}
        self.propre = {i for i, o in self.sources.items() if hote(o["url"]) in propres}      # sites voués à la discipline
        from . import audit
        noms_b = {sans_accents(y["nom"]) for y in self.site["banques"]}
        self.alias = "|".join(re.escape(m) for o in audit.concours([x["code"] for x in audit.disciplines()]) if sans_accents(o["nom"]) in noms_b for m in o["mots"].split()) or "\0"      # « brevet », « dnb »
        self.une_matiere = {}      # {site: matière} : les sites dont presque tout relève d'une seule matière
        self.genre = {i: self.genre_site(o, nat.get(hote(o["url"]), "")) for i, o in self.sources.items()}

    @staticmethod
    def genre_site(o, nature):
        """« cours » : site de cours · « universite » : site général d'université · « ecole » · « institution » · « presse »"""
        if re.search(r"\bcours\b|numerique|dossiers, cours", nature):
            return "cours"
        if PRESSE.search(nature):
            return "presse"
        if INSTITUTION.search(nature):
            return "institution"
        if ECOLE.search(nature):
            return "ecole"
        chemin = [x for x in urllib.parse.urlsplit(o["url"]).path.split("/") if x and not re.fullmatch(r"fr|index\.\w+", x)]
        return "universite" if o["type"] == "universite" and not chemin else "cours"

    # ── cours ──
    def notes(self, x):
        cl, t = self.cl, x["titre"] + " " + x.get("lien", "")
        N, tm = dict(cl.noter(t, x.get("texte", ""))), self.seuls(t)
        for c in N:
            if any(w <= tm for w in self.titres[c]):      # le titre du chapitre est dans celui du document
                N[c] = round(N[c] * 1.35, 2)
            w = self.noms[cl.domaine[c]]
            if len(w) >= 2 and w <= tm:
                N[c] = round(N[c] * 1.35, 2)
        seule = self.une_matiere.get(x.get("source", ""))
        if seule:
            N = {c: v for c, v in N.items() if cl.domaine[c] == seule}
        return sorted(N.items(), key=lambda y: -y[1])

    def lointain(self, x, L, g):
        """Peu de mots en commun avec le programme : écarté, sauf si le titre, sur un site de cours, nomme un chapitre ou sa matière."""
        cl = self.cl
        m = {w for w in self.seuls(x["titre"]) if sum(w in y for y in self.noms.values()) < 2}
        for c, n in L[:3] if g == "cours" else []:
            if n >= 2.5 and (m & self.noms[cl.domaine[c]] or any(w <= m for w in self.titres[c])):
                return "reserve", [cl.notion(c, x["titre"], x.get("texte", ""))], "peu de mots en commun avec le programme"
        return "ecarte", [], "trop loin du programme"

    def cours(self, url, x):
        """→ ("range", [cible], raison) · ("doute", [cibles], raison) · ("ecarte", [], raison)"""
        L, cl = self.notes(x), self.cl
        x["notes"] = [list(y) for y in L[:4]]
        g, ti = self.genre.get(x.get("source", ""), "cours"), sans_accents(x["titre"])
        if not re.search(r"[a-z]{3}", ti):      # sans titre : l'adresse en tient lieu
            m = re.sub(r"-a\d{6,}$", "", urllib.parse.unquote(urllib.parse.urlsplit(url).path).strip("/").rsplit("/", 1)[-1].rsplit(".", 1)[0])
            x["titre"] = re.sub(r"[-_]+", " ", m)[:1].upper() + re.sub(r"[-_]+", " ", m)[1:]
            ti = sans_accents(x["titre"])
            if len(ti) < 6:
                return "ecarte", [], "sans titre"
        x["titre"] = re.sub(r"^(voir|lire|consulter|decouvrir|découvrir) (?=(la |le |les |l['’])(m[ée]thod|cours|fiche|texte|chapitre))", "", x["titre"], flags=re.I)
        x["titre"] = x["titre"][:1].upper() + x["titre"][1:]
        if re.search(r"\(page (?!1\b)\d+\)", ti):
            return "ecarte", [], "suite d'un document déjà proposé"
        if re.match(r"(biographie|publications?|bibliographie|equipe|lire l.article|en savoir plus)( et publications)?\W*$|(vous avez cherche|resultats? (de|pour)|page (non|introuvable)|erreur 404|(accueil|ressources?|sommaire|plan du site|recherche|documents?|actualites?)\W*$)", ti):
            return "ecarte", [], "page de service"
        if re.match(r"\S*/\S*-\S*-|-\S+/\S+-", x["titre"]) or "/" in x["titre"] and " " not in x["titre"].strip():
            return "ecarte", [], "titre illisible"
        if g != "cours":
            if ADMIN_DOC.search(ti) or PAGE_MORTE.search(url):
                return "ecarte", [], "vie de l'établissement ou liste d'articles"
            if g == "universite" and x.get("doc") != "pdf" and not ENSEIGNE.search(ti + " " + sans_accents(x.get("lien", ""))):
                return "ecarte", [], "page d'université sans document d'enseignement"
        if presentation(url, x["titre"], x.get("texte", "")):
            return "ecarte", [], "présente une formation ou un événement"
        if not L or L[0][1] < NET_SEUL:
            return self.lointain(x, L, g)
        c, n = L[0]
        suiv = L[1][1] if len(L) > 1 else .2 * n
        autre = next((v for k, v in L if cl.domaine[k] != cl.domaine[c]), .2 * n)
        # note modeste, mais un seul chapitre ressemble vraiment, et le titre porte un de ses mots à lui
        if (g == "cours" or x.get("source") in self.propre) and n >= NET_SEUL and n >= ECART_SEUL * suiv and any(m in cl.profil[c] and cl.idf[m] >= self.rare for m in self.seuls(x["titre"])):
            return self.placer(url, x, c, n, suiv, autre)
        if n < FAIBLE:
            return self.lointain(x, L, g)
        if g != "cours" and n < (NET if x.get("source") in self.propre else NET_LARGE):
            return "ecarte", [], "trop peu sûr, sur un site généraliste"
        if n >= NET and (n >= ECART * suiv or n >= ECART_MATIERE * autre):
            return self.placer(url, x, c, n, suiv, autre)
        # une seule possibilité par matière : la question est plus simple
        vus, choix = set(), []
        for k, v in L[:4]:
            if cl.domaine[k] not in vus and v >= .5 * n:
                vus.add(cl.domaine[k])
                choix.append(k)
        if len(choix) < 2:
            choix = [k for k, _ in L[:3]]
        return "doute", [cl.notion(k, x["titre"], x.get("texte", "")) for k in choix[:3]], "hésitation entre plusieurs chapitres" if n >= NET else "ressemblance moyenne"

    def placer(self, url, x, c, n, suiv, autre):
        """Le document est près d'un chapitre ; avant de le poser, son titre et la rubrique du site où il se trouve doivent le confirmer."""
        cl = self.cl
        d, r = cl.domaine[c], n / max(autre, .1)
        doute = self.doute(url, x, d, n, r)
        if doute:
            return "reserve", [cl.notion(c, x["titre"], x.get("texte", ""))], doute
        # la matière est claire, pas le chapitre : le document vaut pour toute la matière
        freres = [k for k, v in cl.domaine.items() if v == d]
        if len(freres) > 1 and n < CHAPITRE * suiv and cl.notion(c, x["titre"]) == c:
            return "range", [entier(d)], ""
        return "range", [cl.notion(c, x["titre"], x.get("texte", ""))], ""

    def doute(self, url, x, d, n, r):
        """Raison de ne pas ranger d'office dans la matière d, ou « »"""
        cl = self.cl
        nm = len(cl.propres)
        tm = {m for m in self.seuls(x["titre"]) if cl.partage[m] and cl.partage[m] <= max(2, nm // 5)}
        P = collections.Counter(k for k, w in cl.propres.items() for m in tm if m in w)
        autres = max((v for k, v in P.items() if k != d), default=0)
        ti = sans_accents(x["titre"])
        if any(ti.startswith(sans_accents(re.split(r" et |,", y["nom"])[0])) for y in self.site["domaines"] if y["id"] == d):
            return ""
        if self.une_matiere.get(x.get("source", "")) == d:      # le site n'enseigne que cette matière
            return "" if n >= NET or ENSEIGNE.search(ti) or re.search(r"\b(colles?|devoir|ds|dm|sujet|concours blanc|evaluation|interro\w*|chapitre|complement|revisions?)\b", ti) else "rien dans le titre ne confirme la matière"
        # la rubrique du site (« /droit-de-la-famille/… ») contredit-elle la matière ?
        dossiers = [y for y in urllib.parse.urlsplit(url).path.strip("/").split("/")[:-1] if not re.search(r"\d{4}|^(fr|www|content|download|archives.*|wp-content)$", y)]
        rub = self.rubrique(" ".join(re.sub(r"[-_]+", " ", urllib.parse.unquote(y)) for y in dossiers))
        if rub and d not in rub and r < 2 and P[d] <= max(P[k] for k in rub):
            return "rangé ailleurs sur son propre site"
        if nm > 2 and d not in rub:
            g = self.genre.get(x.get("source", ""), "cours")
            if n < 12 and P[d] <= autres and r < 3 or P[d] < autres and r < 2 and n < 20:
                return "le titre convient aussi bien à une autre matière"
            if g == "institution" and n < 15 and P[d] < 3 or g == "presse" and n < 12 and r < 2:
                return "trop peu sûr, sur un site qui n'enseigne pas"
            if not P[d] and (n < SEUL or r < (2.2 if autres else 2)):
                return "rien dans le titre ne confirme la matière"
            if P[d] < autres and r < 1.5:
                return "le titre fait aussi penser à une autre matière"
        return ""

    def rubrique(self, t):
        """Les matières que désigne un nom de rubrique, ou un ensemble vide."""
        m = self.seuls(t) - {"droit", "public", "prive"}
        P = {d: len(m & (w - {"droit", "public", "prive"})) for d, w in self.noms.items()}
        haut = max(P.values(), default=0)
        return {d for d, v in P.items() if v == haut} if haut else set()

    # ── annales ──
    EPREUVES = ("Note de synthèse", "Grand oral", "Cas pratiques", "Cas pratique", "Culture générale", "Dissertation", "Contraction de texte", "Composition", "Résumé de texte", "Version", "Thème", "Anglais", "Entretien", "Admissibilité", "Admission")

    ABREGES = {"hist": "histoire", "his": "histoire", "geo": "géographie", "all": "allemand", "esp": "espagnol", "ita": "italien", "ang": "anglais", "eco": "économie", "phi": "philosophie", "philo": "philosophie", "qc": "questions contemporaines", "qrc": "questions à réponses courtes", "ce": "externe", "ci": "interne", "tc": "3e concours", "3c": "3e concours", "cpci": "cycle préparatoire interne", "cptc": "cycle préparatoire 3e concours", "ext": "externe", "int": "interne", "att": "attaché", "penal": "pénal", "prat": "pratique", "ag": "administration générale", "urba": "urbanisme", "synthese": "synthèse", "economie": "économie", "specialisation": "spécialisation", "preparatoire": "préparatoire", "troisieme": "3e concours", "eme": "3e concours"}
    CREUX = set("tous toutes externe interne special complementaire complementaires professionnel public acces aptitude reponses et de la le les l d concours officier a".split())
    RIEN = re.compile(r"^(principal|principaux|arial|def|pour|publication|parcours|concours|concoursira|du|isp|prepa|psdte|adj|off|cre|detaille|ex|acces|n°|telecharger|epreuves?|dsgj|consulter|voir|bonne|option|ope|mme|modele|cnal|presidente?|mard|&|[b-df-z])$")

    def epreuve(self, n, dom, plat):
        """Nom d'épreuve remis en forme : accents, abréviations (« droit admini » → « Droit administratif »)."""
        n = re.sub(r"([a-zà-ÿ])([A-ZÀ-Ý])", r"\1 \2", n)
        L = [self.ABREGES.get(sans_accents(w), w) for w in n.split() if not self.RIEN.match(sans_accents(w))]
        n = " ".join(w for i, w in enumerate(L) if w not in L[:i]) or n
        n = re.sub(r"\b(.{8,})(.*?) \1\b", r"\1\2", re.sub(r"\bET\b", "et", n), flags=re.I)
        n = re.sub(r"^de(?=droit|proc)", "", n, flags=re.I)
        if sans_accents(n) in ("externe", "interne", "3e concours"):
            n = "Épreuve écrite, " + n.lower()
        for e in self.EPREUVES:
            if re.search(r"(?<![a-z])%s(?![a-z])" % sans_accents(e).replace(" ", "[ _-]+").replace("pratiques", "pratiques?"), plat):
                d = next((d for d in self.site["domaines"] if d["id"] == dom), None)      # « Composition » seule confondrait deux sujets de la même session
                return "%s : %s" % (e, d["nom"][:1].lower() + d["nom"][1:]) if d and e in ("Cas pratiques", "Cas pratique", "Composition", "Dissertation") and len(d["nom"]) < 40 else e
        d = next((d for d in self.site["domaines"] if d["id"] == dom), None)
        m = self.seuls(n)
        accents = {sans_accents(w): w for y in self.site["domaines"] for w in re.findall(r"[^\W\d_]{4,}", y["nom"].lower())}
        accents.update(procedure="procédure", redaction="rédaction", preparation="préparation", actualite="actualité", actualites="actualités", reponses="réponses", reflexion="réflexion", europeen="européen", europeenne="européenne", numerique="numérique", generale="générale", general="général", ecrite="écrite", economie="économie", geographie="géographie", francais="français")
        mts = n.split()
        while len(mts) > 2 and len(mts[-1]) <= 4 and sans_accents(mts[-1]) not in accents:
            mts.pop()
        n = " ".join(mts)
        propre = " ".join(accents.get(sans_accents(w), w) if w.islower() or w.istitle() or w.isupper() else w for w in n.split())
        propre = propre[:1].upper() + propre[1:]
        if d and re.search(r" et |,", d["nom"]) and m:      # matière composée : le document ne porte que sur une partie
            return propre
        if d:
            nom = self.seuls(d["nom"] + " " + d.get("court", "") + " " + d.get("reconnaitre", ""))
            if all(any(y.startswith(z) or z.startswith(y) for z in nom if min(len(y), len(z)) >= 2) for y in m):
                return d["nom"]
        n = re.sub(r"(\s+(des?|du|la|le|les|et|en|d|l))+$", "", n, flags=re.I)
        return n.capitalize() if n.isupper() else n

    def annale(self, u, x, epreuves=()):
        """Champs devinés d'une annale : banque, année, épreuve, matière, nature, vue ; « manque » dit ce qui n'a pas pu l'être."""
        s = self.site
        plat = sans_accents(urllib.parse.unquote(u) + " " + x["titre"] + " " + x.get("lien", ""))
        src = self.sources.get(x.get("source", ""), {})
        nomme = lambda t: next((y["id"] for y in s["banques"] if re.search(r"(?<![a-z])%s(?![a-z])" % re.escape(sans_accents(y["nom"])), t)), "")
        rq = src.get("remarque", "")
        b = x.get("banque") or rq.startswith("concours : ") and (nomme(sans_accents(x["titre"] + " " + x.get("lien", ""))) or nomme(sans_accents(rq[11:]))) or ""
        b = b or next((y["id"] for y in s["banques"] if y.get("site") and hote(y["site"]) == hote(u)), "") or nomme(plat)
        b = b or next((y["id"] for y in s["banques"] if re.search(r"(?<![a-z])%s(?![a-z])" % re.escape(sans_accents(y["nom"])), plat + " " + sans_accents(src.get("nom", "") + " " + src.get("url", "") + " " + src.get("remarque", "")))), "")
        if not b and len(s["banques"]) == 1:
            b = s["banques"][0]["id"]
        officiel = src.get("type") == "officiel"
        oral = bool(re.search(r"\boral|oraux\b", plat))
        g = x.get("nature") or nature_devinee(u, x["titre"] + " " + x.get("lien", ""))
        if not g and re.search(r"annales?|epreuves?|sujets?|copies?|\bqrc\b|dissertation|cas pratique|composition|dossier|note administrative", plat):
            g = "enonce"
        hors = ADMIN_DOC.search(re.sub(r"[_-]+", " ", sans_accents(urllib.parse.unquote(u).rsplit("/", 1)[-1] + " " + x["titre"] + " " + x.get("lien", "")))) or g in ("rapport", "info") and not re.search(r"jury|admissib|epreuve|session|concours|correcteur|examina|president", plat) and not any(re.search(r"(?<![a-z])%s(?![a-z])" % re.escape(sans_accents(y["nom"])), plat) for y in s["banques"]) or not g and re.search(r"presentation|atelier|support|courrier|lettre|\bnote (aux|-)|livret|plaquette|calendrier|directive|reforme", plat)
        # la matière se lit dans le nom du document, jamais dans celui du site (« fonction-publique.gouv.fr » n'est pas « finances publiques »)
        dom = self.mat.noter(re.sub(r"[-_.%+]+", " ", urllib.parse.unquote(urllib.parse.urlsplit(u).path.rstrip("/").rsplit("/", 1)[-1])) + " " + x["titre"] + " " + x.get("lien", ""))
        lieu = False
        if not dom and officiel and g and rq and not src.get("nom", "").endswith(" — annales"):      # site voué à une matière (« APMEP, mathématiques ») : ses sujets en sont, et portent le nom du lieu
            dom = self.mat.noter(src.get("nom", ""))
            lieu = bool(dom)
        if not dom and (g in ("rapport", "info") or re.search(r"toutes? (les )?(epreuves|matieres)|general|synthese|note de synthese|culture", plat)):
            dom = "*"
        if not dom and officiel and g:      # sujet d'un concours, sans matière nommée : il vaut pour toutes
            dom = "*"
        court = next((d.get("court") or d["nom"] for d in s["domaines"] if d["id"] == dom), "Rapport général" if dom == "*" and g == "rapport" else "Toutes matières" if dom == "*" else "")
        connus = [d["nom"] for d in s["domaines"]] + list(epreuves)
        n = self.epreuve(epreuve_devinee(x["titre"], [y["nom"] for y in s["banques"]] + [y["id"] for y in s["banques"]], court, connus), dom, plat)
        n = re.sub(r"^((%s)\b\s*|((de|du|des|la|le|les|n°)\b|[dl]['’]) *)+" % "|".join(re.escape(y["nom"]) for y in s["banques"]), "", n, flags=re.I).strip() or court
        n = re.sub(r"^([A-Za-z] )+(?=\S)", "", n)
        vides = set(re.findall(r"[a-z0-9]+", sans_accents(n))) <= self.CREUX | set(re.findall(r"[a-z]+", " ".join(sans_accents(y["nom"]) for y in s["banques"])))
        if dom == "*" and (vides or g == "rapport" and re.search(r"\b(mme|mr?\.|pdte?|president\w*)(?![a-z])", re.sub(r"[_+%-]+", " ", plat))):
            n = "Rapport général" if g == "rapport" else "Toutes matières"
        n = n[:1].upper() + n[1:]
        gr = re.search(r"\b(groupe(?:ment)?)s? ([a-e]\d?|[1-9]|i{1,3})\b(?! [a-zéû]+ 20\d\d)", sans_accents(x["titre"]).replace("_", " "))      # « groupement B », « groupe 1 » : la lettre fait l'épreuve
        if gr and not re.search(r"\b%s %s\b" % gr.groups(), sans_accents(n)):
            n = re.sub(r"\b(groupe(?:ment)?)s?\b", lambda m: m[1] + " " + gr[2].upper(), n, count=1, flags=re.I)
        if lieu and n != court:
            n = re.sub(r"^((%s|g[ée]n[ée]rale?|s[ée]rie|voie|pro|professionnelle)\b\s*)+" % self.alias, "", n, flags=re.I).strip() or court
            n = "Tous les sujets de l'année" if re.match("ann[ée]e", n, re.I) else n[:1].upper() + n[1:]
            q = plat.replace("_", " ")      # deux séries, deux sessions la même année : deux épreuves
            n += " (série professionnelle)" if re.search(r"\bpro(fessionnelle)?\b", q) else ""
            ti = sans_accents(x["titre"])
            n += " (septembre)" if re.search(r"septembre|\bsept\b|remplacement", ti if re.search(r"\b(janvier|mars|avril|mai|juin|juillet|septembre|octobre|novembre|decembre)\b", ti) else q) else ""
        manque = [nom for v, nom in ((b, "le concours"), (x.get("annee"), "l'année"), (dom, "la matière"), (n, "l'épreuve"), (g, "la nature")) if not v]
        if hors:
            manque += ["un sujet ou un rapport"]
        return {"b": b, "y": x.get("annee", ""), "n": n, "d": dom, "g": g or "enonce", "v": "oraux" if oral else "ecrits", "manque": manque}


def texte_de(url, pages=3):
    """Le début d'un document, pour le classer ; « » s'il est illisible."""
    from .lire import page_html, pages_pdf, telecharger
    try:
        f, typ = telecharger(url, frais=60)
        return " ".join(" ".join(pages_pdf(f)[:pages] if typ == "pdf" else [page_html(f, url)[0]]).split())[:5000]
    except Exception:
        return ""


def annee_lue(url):
    """Année de la session, lue sur la première page d'un PDF ; « » si elle n'y est pas."""
    from .lire import pages_pdf, telecharger
    try:
        f, typ = telecharger(url, frais=60)
        t = sans_accents(" ".join(pages_pdf(f)[:1]))[:1500] if typ == "pdf" else ""
    except Exception:
        return ""
    m = re.search(r"(?:session|concours|annee|examen|rentree)\D{0,60}(20[0-4]\d)", t)
    if m:
        return m.group(1)
    L = set(re.findall(r"(?<!\d)(20[0-4]\d)(?!\d)", t[:500]))
    return L.pop() if len(L) == 1 else ""


def noter_liens(projet, verd):
    f, jour = projet.controles / "liens.json", datetime.date.today().isoformat()
    with VERROU:
        d = lire_json(f, {})
        d.update({u.split("#")[0]: dict(r, date=jour) for u, r in verd.items()})
        ecrire_json(f, d)


def enregistrer_annale(projet, site, u, c, sujet=""):
    """Ajoute l'épreuve et son document. → nombre de documents ajoutés"""
    noms = {"enonce": "Énoncé", "rapport": "Rapport du jury", "corrige": "Corrigé", "methode": "Méthodes", "info": "Statistiques", "video": "Vidéo", "autre": "Document"}
    idt = slug("%s-%s-%s%s" % (c["b"], c["y"], "oral-" if c["v"] == "oraux" else "", c["n"]))
    s = next((o["id"] for o in projet.table("sources") if hote(u) in o["hotes"].split()), "")
    projet.ajouter("epreuves", [{"id": idt, "annee": c["y"], "banque": c["b"], "epreuve": c["n"], "filieres": site.get("filiere_annales") or "*", "domaines": c["d"], "vue": c["v"], "sujet": sujet}])
    return projet.ajouter("documents", [{"epreuve": idt, "nature": c["g"], "libelle": noms.get(c["g"], "Document"), "url": u, "source": s}])[0]


class Tri:
    """Le tri en arrière-plan ; l'écran en lit l'avancement."""

    def __init__(self, projet, tout=False):
        self.p, self.tout_refaire = projet, tout
        self.fini, self.arret, self.etape, self.debut, self.bilan = False, False, "Lecture des documents", __import__("time").time(), collections.Counter()

    def lancer(self):
        import threading
        threading.Thread(target=self.faire, daemon=True).start()
        return self

    def faire(self):
        try:
            self.trier()
        finally:
            self.fini = True
        return self.bilan

    def trier(self):
        p, T = self.p, Trieur(self.p)
        L = [(u, x) for u, x in p.candidats().items() if not x["etat"] and (self.tout_refaire or not x.get("avis"))]
        fait, ranges = self.classer(T, L)
        # annales
        eps, annales, nd, sans_annee = {o["epreuve"] for o in p.table("epreuves")}, [], 0, []
        # sessions déjà complètes (six épreuves au moins) : un document de même matière et de même nature y serait un doublon
        sessions, natures = collections.Counter((o["banque"], o["annee"]) for o in p.table("epreuves")), collections.defaultdict(set)
        for o in p.table("documents"):
            natures[o["epreuve"]].add(o["nature"])
        complets = {(o["banque"], o["annee"], d, g) for o in p.table("epreuves") if sessions[(o["banque"], o["annee"])] >= 6 for d in o["domaines"].split() for g in natures[o["id"]]}
        for u, x in sorted((y for y in L if y[1]["genre"] == "annale"), key=lambda y: y[1].get("annee", ""), reverse=True):
            c = T.annale(u, x, sorted(eps))
            if (c["b"], c["y"], c["d"], c["g"]) in complets:
                fait[u] = {"avis": "ecarte", "champs": c, "raison": "déjà là : la session est complète"}
                continue
            if not c["manque"]:
                avis = "range"
                annales.append((u, x, c))
            elif c["manque"] == ["l'année"]:
                avis = "ecarte"
                if len(sans_annee) < 120:
                    sans_annee.append((u, x, c))
            elif len(c["manque"]) == 1 and c["manque"][0] not in ("la nature", "un sujet ou un rapport") and nd < QUESTIONS:
                avis, nd = "doute", nd + 1
            else:
                avis = "ecarte"
            fait[u] = {"avis": avis, "champs": c, "raison": "" if avis == "range" else "il manque " + ", ".join(c["manque"])}
        # le même document en double : celui du site officiel l'emporte sur une copie
        meilleur = {}
        for u, x, c in annales:
            k = (c["b"], c["y"], slug(c["n"]), c["v"], c["g"])
            meilleur[k] = min(meilleur.get(k, 99), self.rang(u, c["b"]))
        for u, x, c in list(annales):
            r = self.rang(u, c["b"])
            if r > meilleur[(c["b"], c["y"], slug(c["n"]), c["v"], c["g"])]:
                annales.remove((u, x, c))
                fait[u].update(avis="ecarte", raison="déjà là, sur un site plus officiel")
        # il ne manque que l'année : elle est souvent écrite sur la première page du document
        self.etape = "Lecture des sujets sans date"
        with cf.ThreadPoolExecutor(max_workers=4) as ex:
            for (u, x, c), an in zip(sans_annee, ex.map(lambda y: "" if self.arret else annee_lue(y[0]), sans_annee)):
                if an and int(an) >= datetime.date.today().year - 5:
                    c.update(y=an, manque=[])
                    x["annee"] = an
                    fait[u] = {"avis": "range", "champs": c, "raison": "", "annee": an}
                    annales.append((u, x, c))
        p.changer_candidats({u: d for u, d in fait.items()})
        self.rang("", "")
        # chaque lien rangé est ouvert une fois ; ceux que l'exploration vient de lire, un par site et par genre : le site accepte-t-il l'affichage à côté de la page ?
        a_voir = [u for u, _ in ranges] + [u for u, _, _ in annales]
        verd, n = {}, 0
        par_hote = collections.defaultdict(list)
        cand, genres = p.candidats(), set()
        for u in a_voir:
            genre = (hote(u), en_pdf(u))
            if cand.get(u, {}).get("ouvert") and genre in genres:
                verd[u] = {"verdict": "ok", "code": 200}
            else:
                genres.add(genre)
                par_hote[hote(u)].append(u)
        a_voir = [u for L2 in par_hote.values() for u in L2]

        def serie(us):
            nonlocal n
            for u in us:
                if self.arret:
                    return
                verd[u] = mod_liens.juger(u)
                n += 1
                self.etape = "Contrôle des liens : %d sur %d" % (n, len(a_voir))
        with cf.ThreadPoolExecutor(max_workers=12) as ex:
            list(ex.map(serie, [us[i::3] for us in par_hote.values() for i in range(3)]))      # trois liens à la fois par site
        noter_liens(p, verd)
        self.etape = "Enregistrement"
        ids = assurer_types(p, {x["genre_doc"] for _, x in ranges})
        ok = lambda u: verd.get(u, {}).get("verdict") in ("ok", "refuse")
        lignes, change = [], {}
        for u, x in ranges:
            if u not in verd:
                continue
            if ok(u):
                lignes.append({"cible": x["cibles"][0], "type": ids[x["genre_doc"]], "libelle": libelle(x["titre"]), "url": u, "source": x["source"]})
                change[u] = {"etat": "pris", "auto": True}
            else:
                change[u] = {"etat": "rejet", "auto": True, "raison": "le lien ne s'ouvre pas (%s)" % verd[u]["verdict"]}
        with VERROU:
            assurer_entiers(p, {o["cible"] for o in lignes})
            self.bilan["cours"] = p.ajouter("ressources", lignes)[0]
            site = p.site()
            for u, x, c in annales:
                if u in verd and ok(u):
                    self.bilan["annales"] += enregistrer_annale(p, site, u, c)
                    change[u] = {"etat": "pris", "auto": True}
                elif u in verd:
                    change[u] = {"etat": "rejet", "auto": True, "raison": "le lien ne s'ouvre pas (%s)" % verd[u]["verdict"]}
            for u, d in fait.items():
                if d["avis"] in ("ecarte", "reserve"):
                    change[u] = {"etat": "rejet", "auto": True}
                    self.bilan["reserve" if d["avis"] == "reserve" else "ecartes"] += 1
                elif d["avis"] == "doute":
                    self.bilan["questions"] += 1
            p.changer_candidats(change)
            self.pages_officielles()
        self.rattacher()

    def rang(self, u, banque):
        """Du plus officiel (0 : le site du concours) à la simple copie (9)."""
        if not hasattr(self, "_rangs"):
            from . import audit
            connus = {sans_accents(o["nom"]): o for o in audit.concours(lire_json(self.p.dossier / "etat-des-lieux.json", {}).get("secteurs", []))}
            self._rangs = {b["id"]: (b.get("site", ""), connus.get(sans_accents(b["nom"]), {}).get("annales", "").split()) for b in self.p.site()["banques"]}
        site, pages = self._rangs.get(banque, ("", []))
        bout = lambda v: ".".join(hote(v).split(".")[-2:])
        if site and bout(u) == bout(site):
            return 0
        return next((i + 1 for i, v in enumerate(pages) if hote(v) == hote(u)), 9)

    def pages_officielles(self):
        """Un concours resté sans annale reçoit au moins un renvoi vers sa page officielle."""
        p, an = self.p, str(datetime.date.today().year)
        faits = {o["banque"] for o in p.table("epreuves")}
        site = p.site()
        for b in site["banques"]:
            page = self._rangs.get(b["id"], ("", []))[1] if b["id"] not in faits and hasattr(self, "_rangs") else []
            if page and mod_liens.juger(page[0])["verdict"] == "ok":
                self.bilan["annales"] += enregistrer_annale(p, site, page[0], {"b": b["id"], "y": an, "n": "Toutes les sessions", "d": "*", "g": "autre", "v": "ecrits"})

    def classer(self, T, L):
        """Les cours : → ({adresse: avis}, [rangés d'office])"""
        p, fait, ranges, vus = self.p, {}, [], set()
        deja = {MEME_PAGE.sub(" ", sans_accents(o["libelle"])).strip() for o in p.table("ressources")}
        for u, x in sorted((y for y in L if y[1]["genre"] == "cours"), key=lambda y: -(y[1]["notes"][0][1] if y[1].get("notes") else 0)):
            avis, cibles, raison = T.cours(u, x)
            k = MEME_PAGE.sub(" ", re.sub(r"\((page|partie) \d+\)\s*$", "", sans_accents(x["titre"]))).strip()
            if avis != "ecarte" and (k + x["source"] in vus or k in deja and len(k) > 25):
                avis, raison = "ecarte", "en double"
            vus.add(k + x["source"])
            x.update(avis=avis, cibles=cibles, raison=raison, genre_doc=type_de(u, x["titre"], x.get("texte", ""), hote(u) + " " + T.sources.get(x["source"], {}).get("nom", ""), T.genre.get(x["source"], "cours")))
            if avis == "range":
                ranges.append((u, x))
            fait[u] = {k2: x[k2] for k2 in ("avis", "cibles", "raison", "genre_doc", "notes", "titre")}
        # un site dont presque tout relève d'une matière n'en enseigne qu'une : le reste y va aussi
        par_site, entiers = collections.defaultdict(collections.Counter), {entier(d): d for d in T.noms}
        for _, x in ranges:
            i = x["cibles"][0]
            par_site[x["source"]][entiers.get(i) or T.cl.domaine.get(T.cl.de.get(i, i), i)] += 1
        for s, n in par_site.items():
            (d, k), total = n.most_common(1)[0], sum(n.values())
            if total >= 6 and k >= .9 * total and d in T.noms:
                T.une_matiere[s] = d
        # second passage : ce qui vient d'être rangé apprend à mieux reconnaître le reste
        T.cl.apprendre([(T.cl.de[x["cibles"][0]], x["titre"] + " " + x.get("texte", "")[:1500]) for _, x in ranges if x["cibles"][0] in T.cl.de])
        doutes = []
        for u, x in sorted((y for y in L if y[0] in fait), key=lambda y: -(y[1]["notes"][0][1] if y[1].get("notes") else 0)):
            seule = x["source"] in T.une_matiere and fait[u]["avis"] == "reserve"
            if fait[u]["avis"] in ("range", "reserve") and not seule or not seule and not re.match("ressemblance|trop|hésitation", fait[u]["raison"]):
                continue
            avis, cibles, raison = T.cours(u, x)
            if avis in ("range", "reserve") or fait[u]["avis"] == "doute" or seule:
                x.update(avis=avis, cibles=cibles, raison=raison)
                (ranges if avis == "range" else doutes if avis == "doute" else []).append((u, x))
                fait[u].update({k2: x[k2] for k2 in ("avis", "cibles", "raison", "notes", "titre")})
        doutes.sort(key=lambda y: -y[1]["notes"][0][1])
        for u, x in doutes[QUESTIONS:]:
            fait[u].update(avis="reserve", cibles=x["cibles"][:1], raison="ressemblance moyenne")
        return fait, ranges

    def rattacher(self, maxi=80):
        """Vue par notion : lit les sujets et rattache chaque épreuve au chapitre qui s'en détache nettement.

        Les autres restent dans la liste par année ; quelques-unes, les plus proches d'être nettes, sont proposées à l'écran."""
        p, cl = self.p, Classeur(self.p)
        faits = {o["epreuve"] for o in p.table("concordances")} | set(p.etat().get("sans_notion", [])) | set(p.etat().get("sans_notion_auto", []))
        docs = collections.defaultdict(list)
        for o in p.table("documents"):
            docs[o["epreuve"]].append(o)
        L = sorted((o for o in p.table("epreuves") if o["vue"] == "ecrits" and o["id"] not in faits and "*" not in o["domaines"]), key=lambda o: o["annee"], reverse=True)[:maxi]
        n, douteuses = 0, []

        def lire(o):
            nonlocal n
            n += 1
            self.etape = "Vue par notion : %d épreuve(s) sur %d" % (n, len(L))
            chaps = [c for c, d in cl.domaine.items() if d in o["domaines"].split()]
            if len(chaps) == 1:
                return chaps
            t = ""
            for d in sorted(docs[o["id"]], key=lambda d: ("enonce", "corrige", "rapport").index(d["nature"]) if d["nature"] in ("enonce", "corrige", "rapport") else 9)[:2]:
                if self.arret or d["nature"] not in ("enonce", "corrige", "rapport"):
                    break
                t = texte_de(d["url"])
                if len(t) > 600:
                    break
            N = cl.noter(o["epreuve"] + " " + o["sujet"], t, o["domaines"].split()) if len(t) > 600 else []
            if N and N[0][1] >= 7 and (len(N) < 2 or N[0][1] >= 1.25 * N[1][1]):
                return [N[0][0]]
            if N and N[0][1] >= FAIBLE:
                douteuses.append((N[0][1], o["id"]))
            return []
        with cf.ThreadPoolExecutor(max_workers=4) as ex:
            out = [{"chapitre": c, "epreuve": o["id"], "theme": ""} for o, C in zip(L, ex.map(lire, L)) for c in C]
        with VERROU:
            self.bilan["notions"] = p.ajouter("concordances", out)[0]
            et, gardees = p.etat(), {i for _, i in sorted(douteuses, reverse=True)[:QUESTIONS]} | {o["epreuve"] for o in out} | faits
            et["sans_notion_auto"] = sorted(set(et.get("sans_notion_auto", [])) | {o["id"] for o in p.table("epreuves") if o["vue"] == "ecrits" and o["id"] not in gardees})
            p.ecrire_etat(et)


def libelle(t, n=60):
    """Un titre court et propre pour le bouton."""
    t = re.sub(r"[\U0001F300-\U0001FAFF☀-➿️]", "", " ".join(t.split())).strip(" -–—|:»«")
    t = re.sub(r"\s*[|–—-]\s*(cours-de-droit\.net|jurislogic|doctrine|accueil)\s*$", "", t, flags=re.I)
    return t if len(t) <= n else t[:n - 1].rpartition(" ")[0].rstrip(" ,;:–-(") + "…"


def annuler(projet):
    """Défait tout le tri automatique : les documents reviennent en attente, les liens posés d'office sont ôtés."""
    with VERROU:
        C = projet.candidats()
        poses = {u for u, x in C.items() if x.get("auto") and x["etat"] == "pris"}
        for t in ("ressources", "documents"):
            projet.ecrire_table(t, [o for o in projet.table(t) if o["url"] not in poses])
        reste = {o["epreuve"] for o in projet.table("documents")}
        projet.ecrire_table("epreuves", [o for o in projet.table("epreuves") if o["id"] in reste])
        projet.ecrire_table("concordances", [o for o in projet.table("concordances") if o["epreuve"] in reste])
        projet.changer_candidats({u: {"etat": "", "avis": "", "auto": False} for u, x in C.items() if x.get("auto")})
        occupes = {o["cible"] for o in projet.table("ressources")}
        for f in (projet.donnees / "programme").glob("*--*.json"):
            v = lire_json(f)
            if any(c.get("general") and c["id"] not in occupes for c in v.get("chapitres", [])):
                v["chapitres"] = [c for c in v["chapitres"] if not c.get("general") or c["id"] in occupes]
                ecrire_json(f, v)
        et = projet.etat()
        if et.pop("sans_notion_auto", None):
            projet.ecrire_etat(et)
    return len(poses)


def retirer(projet, urls, etat):
    """Ôte du site des documents rangés d'office. etat : « » = à revoir, « rejet » = retiré"""
    with VERROU:
        for t in ("ressources", "documents"):
            projet.ecrire_table(t, [o for o in projet.table(t) if o["url"] not in urls])
        reste = {o["epreuve"] for o in projet.table("documents")}
        projet.ecrire_table("epreuves", [o for o in projet.table("epreuves") if o["id"] in reste])
        projet.ecrire_table("concordances", [o for o in projet.table("concordances") if o["epreuve"] in reste])
        projet.changer_candidats({u: dict({"etat": etat, "auto": False}, **({"avis": "doute"} if etat == "" else {})) for u in urls})
