"""Proposer un chapitre à un document, sans intelligence artificielle : par les mots qu'il partage avec le programme.

Le classement s'améliore à mesure que l'on valide : les mots des documents déjà rangés dans un chapitre lui sont ajoutés.
Il propose ; c'est toujours l'utilisateur qui décide.
"""
import collections
import math
import re
import unicodedata

VIDES = set("""le la les l un une des de du d et en a au aux dans par pour sur avec depuis est sont que qui quel quelle quels quelles comment ou son sa ses leur
leurs entre vers sous plus se ne pas ce cet cette ces il elle ils elles on nous vous je tu etre avoir fait faire peut tout tous toute toutes meme aussi ainsi mais donc
car si comme sans chez apres avant lors dont fois deux trois quatre cours chapitre page pages document exercice exercices partie notion notions introduction conclusion
programme annee annees classe eleve eleves etudiant etudiants site http https www html pdf copyright droits reserves contact accueil menu recherche mentions legales""".split())


def sans_accents(t):
    t = unicodedata.normalize("NFD", t.lower())
    return "".join(c for c in t if not unicodedata.combining(c)).replace("œ", "oe").replace("æ", "ae")


BANALES = {("regime", "juridi"), ("cadre", "juridi"), ("notion", "juridi"), ("politi", "publiq"), ("condit", "effets")}      # paires de mots qui ne désignent aucun chapitre


def mots(t):
    """Racines (six premières lettres) des mots utiles, plus les paires de mots voisins."""
    L = [m for m in re.findall(r"[a-z0-9]{3,}", sans_accents(t)) if m not in VIDES and not m.isdigit()]
    r = [m[:6] for m in L]
    return r + [a + " " + b for a, b in zip(r, r[1:]) if (a, b) not in BANALES]


SIECLES = {x: n for n, x in enumerate("xi xii xiii xiv xv xvi xvii xviii xix xx xxi".split(), 11)}


def annees(t):
    """Les années d'un texte, siècles compris (« XIXe siècle » → 1850)."""
    return [int(x) for x in re.findall(r"(?<!\d)(1\d{3}|20[01]\d)(?!\d)", t)] + [SIECLES[x] * 100 - 50 for x in re.findall(r"\b(%s) ?e?m?e? siecle" % "|".join(sorted(SIECLES, key=len, reverse=True)), sans_accents(t))]


class Classeur:
    def __init__(self, projet):
        self.periodes = {}      # chapitre d'histoire : « 1789-1815 » parmi ses mots clés
        self.profil, self.domaine, self.titre, self.de, self.fil = {}, {}, {}, {}, {}
        self.notions, self.forts = {}, {}
        for (f, d), p in projet.programmes().items():
            for c in p["chapitres"]:
                if c["id"] in self.profil or c.get("general"):      # « Toute la matière » ne ressemble à rien en particulier
                    continue
                w = collections.Counter()
                for t, k in [(c["titre"], 4), (c.get("partie", ""), 1), (c.get("mots", ""), 1)]:
                    for m in mots(t):
                        w[m] += k if t is not c.get("mots") else 0.5
                self.de[c["id"]] = c["id"]
                for n in c.get("notions", []):
                    self.de[n["id"]] = c["id"]
                    self.notions.setdefault(c["id"], []).append((n["id"], n["titre"], set(mots(n["titre"] + " " + n.get("mots", "")))))
                    for m in mots(n["titre"]):
                        w[m] += 3
                    for m in mots(n.get("mots", "")):
                        w[m] += 0.5
                self.profil[c["id"]], self.domaine[c["id"]], self.titre[c["id"]], self.fil[c["id"]] = w, d, c["titre"], f
                for a, b in re.findall(r"(?<!\d)(\d{3,4})-(\d{3,4})(?!\d)", c.get("mots", "")):
                    self.periodes[c["id"]] = (int(a), int(b))
                self.forts[c["id"]] = {m for m, x in w.items() if x >= 3 and " " not in m}
        # le nom de la matière (« droit fiscal ») ne désigne aucun de ses chapitres en particulier (« Sources du droit fiscal ») : il les désigne tous
        for d in projet.site()["domaines"]:
            noms, C = set(mots(d["nom"])), [c for c in self.profil if self.domaine[c] == d["id"]]
            for m in noms if len(C) > 1 and not re.search(r" et |,", d["nom"]) else ():      # un nom composé (« Urbanisme, environnement ») énumère ses chapitres
                for c in C:
                    self.profil[c][m] = 4
                    if len(self.forts[c] - {m}) >= 2:
                        self.forts[c].discard(m)
        # les mots du programme lui-même, matière par matière
        self.propres = collections.defaultdict(set)
        for c, w in self.profil.items():
            self.propres[self.domaine[c]] |= {m for m in w if " " not in m}
        self.partage = collections.Counter(m for w in self.propres.values() for m in w)
        # ce que les validations ont appris
        textes = {u: x.get("texte", "") for u, x in projet.candidats().items()}
        for o in projet.table("ressources"):
            if o["etat"] == "retire":
                continue
            w = collections.Counter(mots(o["libelle"] + " " + textes.get(o["url"], "")[:1500]))
            for c in {self.de[x] for x in o["cible"].split() if x in self.de}:
                for m, _ in w.most_common(40):
                    self.profil[c][m] += 0.6
        sujets = {o["id"]: o["sujet"] for o in projet.table("epreuves")}
        for o in projet.table("concordances"):
            c = self.de.get(o["chapitre"])
            if c:
                for m in set(mots(sujets.get(o["epreuve"], "") + " " + o["theme"])):
                    self.profil[c][m] += 0.6
        self.peser()

    def apprendre(self, L):
        """Ajoute au profil des chapitres les mots de documents sûrs : [(chapitre, texte)]."""
        for c, t in L:
            for m, _ in collections.Counter(mots(t)).most_common(40):
                self.profil[c][m] += 0.6
        self.peser()

    def peser(self):
        n = max(1, len(self.profil))
        df = collections.Counter(m for w in self.profil.values() for m in w)
        self.idf = {m: math.log(1 + n / k) for m, k in df.items()}
        self.norme = {c: math.sqrt(sum((x * self.idf[m]) ** 2 for m, x in w.items())) or 1 for c, w in self.profil.items()}

    def noter(self, titre, texte="", domaine=None):
        """→ [(chapitre, note)] par note décroissante, notes nulles omises"""
        m = collections.Counter()
        for x in mots(titre):
            m[x] += 4
        for x in mots(texte):
            m[x] += 1
        ans = annees(titre) * 3 + annees(texte) if self.periodes else []
        out = []
        for c, w in self.profil.items():
            if domaine and self.domaine[c] not in (domaine if isinstance(domaine, (list, set, tuple)) else [domaine]):
                continue
            s = sum((1 + math.log(k)) * w[x] * self.idf[x] ** 2 for x, k in m.items() if x in w) / self.norme[c]
            if c in self.periodes and len(ans) >= 3:
                a, b = self.periodes[c]
                part = sum(a <= y <= b for y in ans) / len(ans)
                s += 7 * part if part >= .5 else 0
            if s > 0:
                out.append((c, round(s, 2)))
        return sorted(out, key=lambda x: -x[1])

    def proche(self, chapitre, texte):
        """Le texte partage-t-il assez de mots avec le chapitre ? (mots des titres, puis mots clés du programme)"""
        if chapitre in self.periodes:
            ans, (a, b) = annees(texte), self.periodes[chapitre]
            if len(ans) >= 3 and sum(a <= y <= b for y in ans) >= .5 * len(ans):
                return True
        m, forts = set(mots(texte)), self.forts[chapitre]
        tous = [x for x in self.profil[chapitre] if " " not in x]
        return len(m & forts) >= min(3, (len(forts) + 1) // 2) and sum(x in m for x in tous) >= min(6, (len(tous) + 2) // 3)

    def notion(self, chapitre, titre, texte=""):
        """La notion du chapitre qui ressemble le plus au titre du document, ou le chapitre entier."""
        m = set(mots(titre))
        L = sorted(((len(m & w), i) for i, t, w in self.notions.get(chapitre, [])), reverse=True)
        return L[0][1] if L and L[0][0] >= 2 and (len(L) < 2 or L[0][0] > L[1][0]) else chapitre


class Matieres:
    """Reconnaît la matière d'une annale d'après son titre ou son adresse."""

    def __init__(self, site):
        self.mots, n = {}, len(site["domaines"])
        for d in site["domaines"]:
            m = {x for x in mots(d["nom"] + " " + d.get("moyen", "") + " " + d.get("reconnaitre", "")) if " " not in x}
            self.mots[d["id"]] = (m, sans_accents(d.get("court", "")))
        self.communs = {m for w, _ in self.mots.values() for m in w if n > 2 and sum(m in x for x, _ in self.mots.values()) > n / 2}
        if n > 2:      # le nom de la discipline (« Histoire ») ne distingue pas ses matières
            self.communs |= set(mots(re.split(r" [—–-] ", site.get("titre", ""))[0]))

    def noter(self, texte):
        """→ identifiant de la matière la plus ressemblante, ou « » """
        t = re.sub(r"(?<![a-z])(in|ex)ternes?(?![a-z])", " ", sans_accents(texte))      # concours « interne » n'est pas « international »
        m = set(mots(t)) - {"public", "genera", "princi", "specia", "pratiq", "questi", "note", "commun", "commune"}
        best = max(((2 * bool(c and re.search(r"(?<![a-z])%s(?![a-z])" % re.escape(c), t)) + len((w - self.communs) & m), d) for d, (w, c) in self.mots.items()), default=(0, ""))
        return best[1] if best[0] else ""


def type_devine(url, titre, types):
    """Type de ressource d'après les mots de l'adresse et du titre."""
    t = sans_accents(url + " " + titre)
    R = (("video", r"youtu|vimeo|video|dailymotion"), ("qcm", r"qcm|quiz"), ("tp", r"\btp\d|\btp\b|travaux pratiques"), ("ex", r"\btd\d*|travaux diriges|exercice|\bexo|fiche ?td|corrig"),
         ("td", r"\btd\d*|travaux diriges"), ("cas", r"cas pratique"), ("arret", r"arret|jurisprudence"), ("fiche", r"fiche|resume|synthese|memo"), ("article", r"article|dossier|revue"), ("texte", r"texte|extrait"))
    for debut, rx in R:
        if re.search(rx, t):
            for x in types:
                if sans_accents(x["id"] + x["nom"]).startswith(debut) or debut in sans_accents(x["id"]):
                    return x["id"]
    return types[0]["id"] if types else ""


def nature_devinee(url, titre):
    t = sans_accents(url + " " + titre)
    for n, rx in (("rapport", r"rapport|compte.?rendu"), ("corrige", r"corrig|\bsolution|elements de corr|grille de notation|meilleure?s?.?copie|(?<![a-z])copies?(?![a-z])"), ("info", r"statisti|bilan|reglement|notice"), ("enonce", r"sujet|enonce|epreuve|annale|\bds\b")):
        if re.search(rx, t) and not (n == "rapport" and re.search(r"sujet|enonce", t) and not re.search(r"jury|president", t)):
            return n
    return ""


_ACCESSOIRE = re.compile(r"\b(sujets?|enonces?|rapports?|jurys?|corriges?|grilles? de notation( enrichie)?|meilleures?|copies?|annexes?|toutes series|epreuves?|ecrite?s?|orale?s?|oraux|options?|communes?|telecharger|light|vdef|vf|web|bat|version|sessions?|concours|annales?|pages?|pdf|ok|\d+h|"
                         r"(\d+(er)? )?(janvier|fevrier|mars|avril|mai|juin|juillet|aout|septembre|octobre|novembre|decembre))\b|\d+", re.I)


def epreuve_devinee(titre, banques, defaut, connus=()):
    """Nom d'épreuve tiré du nom du document (« Composition de géographie 2026 » → « Composition de géographie »)."""
    t = re.sub(r"[-–—_|,.():]+", " ", titre)
    plat = sans_accents(t)
    if len(plat) != len(t):
        return defaut
    for m in list(_ACCESSOIRE.finditer(plat)) + [m for b in banques for m in re.finditer(r"\b%s\d*\b" % re.escape(sans_accents(b)), plat)]:
        t = t[:m.start()] + " " * (m.end() - m.start()) + t[m.end():]
    L = t.split()
    while L and len(L[-1]) < 3:
        L.pop()
    r = " ".join(L)
    for x in connus:      # même nom, mieux écrit : « procedure penale » → « Procédure pénale »
        if sans_accents(x) == sans_accents(r):
            return x
    return r[:1].upper() + r[1:] if 1 <= len(L) <= 6 and len(r) > 3 else defaut


def annee_devinee(url, titre):
    L = re.findall(r"(?<!\d)(20[0-4]\d)(?!\d)", titre) or re.findall(r"(?<!\d)(20[0-4]\d)(?!\d)", re.sub(r"/(19|20)\d\d[/-]\d\d/", "/", url)) or re.findall(r"(?<!\d)(20[0-4]\d)(?!\d)", url)
    if not L:      # « 17_rapport_oral.pdf », « sujet-si17.pdf »
        L = ["20" + x for x in re.findall(r"/([12]\d)_[A-Za-z][^/]*$", url) + re.findall(r"[a-z]([12]\d)\.pdf$", url)]
    return L[0] if L else ""
