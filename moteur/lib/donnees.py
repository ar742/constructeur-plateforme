"""Lecture et écriture des données d'un projet (un dossier de projets/ = un site).

Tableaux : fichiers .tsv (colonnes séparées par des tabulations, ouvrables dans Excel ou LibreOffice).
Réglages et programmes : fichiers .json. Textes : fichiers .md. Rien d'autre.
"""
import json
import os
import re
import sys
import threading
import time
import unicodedata
from pathlib import Path

OUTIL = Path(__file__).resolve().parents[2]
PROJETS = OUTIL / "projets"
GABARITS = OUTIL / "moteur" / "gabarits"

# Colonnes des tableaux : l'ordre est celui des fichiers.
TABLES = {
    "sources": ["id", "nom", "url", "type", "hotes", "contact", "veille", "remarque"],
    "ressources": ["cible", "type", "libelle", "url", "source", "note", "etat"],
    "epreuves": ["id", "annee", "banque", "epreuve", "filieres", "domaines", "vue", "sujet"],
    "documents": ["epreuve", "nature", "libelle", "url", "source", "note", "etat"],
    "concordances": ["chapitre", "epreuve", "theme"],
    "calendrier": ["banque", "evenement", "debut", "fin", "url", "note"],
    "ecartes": ["url", "raison"],
}
# Colonnes qui identifient une ligne (une ligne identique n'est pas ajoutée deux fois).
CLES = {
    "sources": ["id"], "ressources": ["cible", "url"], "epreuves": ["id"], "documents": ["epreuve", "url"],
    "concordances": ["chapitre", "epreuve"], "calendrier": ["banque", "evenement", "debut"], "ecartes": ["url"],
}
NATURES = ["enonce", "rapport", "methode", "corrige", "video", "info", "autre"]
TYPES_SOURCES = ["officiel", "universite", "professeur", "video", "autre"]
TYPES_DEFAUT = [
    {"id": "cours", "nom": "Cours", "couleur": "accent"},
    {"id": "exos", "nom": "Exos-TD", "court": "Exos", "couleur": "green"},
    {"id": "tp", "nom": "TP", "couleur": "petrole"},
    {"id": "videos", "nom": "Vidéos", "couleur": "violet"},
]
COULEURS_BANQUES = ["vert", "bleu", "rouge", "violet", "orange", "rose", "olive", "petrole", "brun", "ardoise", "encre", "gris"]

ETAPES = [
    (0, "Domaine d'études"), (1, "Cadres, filières, banques et programmes (P0)"), (2, "Recherche des sites"),
    (3, "Remplissage des liens (P1 et P2)"), (4, "Corrections, courriels, validation"), (5, "Vue par notion (concordances)"),
    (6, "Analyses et statistiques des épreuves"), (7, "Pages par chapitre, par filière, Sources"),
    (8, "Outils et labos"), (9, "QCM"), (10, "Contrôle hebdomadaire et export"),
]


VERROU = threading.RLock()      # une seule écriture à la fois des documents proposés


class Erreur(Exception):
    """Erreur expliquée à l'utilisateur, sans trace technique."""


def couples(site):
    """→ [(filière, matière)] : les programmes attendus ; une matière peut n'être enseignée que dans certaines filières (« filieres » : ["ECT"])."""
    return [(f["id"], d["id"]) for f in site["filieres"] for d in site["domaines"] if not d.get("filieres") or f["id"] in d["filieres"]]


def slug(texte, longueur=70):
    t = unicodedata.normalize("NFD", str(texte).lower())
    t = "".join(c for c in t if not unicodedata.combining(c)).replace("œ", "oe").replace("æ", "ae")
    t = re.sub(r"[^a-z0-9]+", "-", t).strip("-")
    if len(t) > longueur:   # coupe entre deux mots
        t = t[:longueur + 1].rpartition("-")[0] or t[:longueur]
    return t.strip("-") or "x"


def lire_texte(chemin):
    brut = Path(chemin).read_bytes()
    for enc in ("utf-8-sig", "cp1252"):
        try:
            return brut.decode(enc).replace("\r\n", "\n").replace("\r", "\n")
        except UnicodeDecodeError:
            continue
    return brut.decode("utf-8", "replace")


def ecrire(chemin, texte):
    """Écrit d'abord à côté, puis remplace : un incident en cours d'écriture ne vide jamais le fichier."""
    chemin = Path(chemin)
    chemin.parent.mkdir(parents=True, exist_ok=True)
    tmp = chemin.with_name(chemin.name + ".tmp")
    with open(tmp, "w", encoding="utf-8", newline="\n") as f:
        f.write(texte)
    for k in range(8):
        try:
            return os.replace(tmp, chemin)
        except PermissionError:      # Windows : le fichier est lu au même instant
            if k == 7:
                raise
            time.sleep(0.05 * (k + 1))


def lire_json(chemin, defaut=None):
    chemin = Path(chemin)
    if not chemin.exists():
        return defaut
    try:
        return json.loads(lire_texte(chemin))
    except json.JSONDecodeError as e:
        raise Erreur("Fichier mal écrit : %s (ligne %d, colonne %d : %s)" % (chemin.name, e.lineno, e.colno, e.msg))


def ecrire_json(chemin, objet):
    ecrire(chemin, json.dumps(objet, ensure_ascii=False, indent=1) + "\n")


def lire_tsv(chemin, colonnes):
    """Liste de dictionnaires. Accepte un fichier enregistré par Excel (BOM, guillemets autour d'une case)."""
    chemin = Path(chemin)
    if not chemin.exists():
        return []
    lignes = [x for x in lire_texte(chemin).split("\n") if x.strip() and not x.startswith("#")]
    if not lignes:
        return []
    tete = [c.strip().strip('"') for c in lignes[0].split("\t")]
    inconnues = [c for c in tete if c and c not in colonnes]
    if inconnues or not any(c in colonnes for c in tete):
        raise Erreur("%s : colonne(s) inattendue(s) %s ; attendu : %s" % (chemin.name, ", ".join(inconnues) or "—", ", ".join(colonnes)))
    sortie = []
    for x in lignes[1:]:
        cases = x.split("\t")
        o = {c: "" for c in colonnes}
        for c, val in zip(tete, cases):
            val = val.strip()
            if len(val) > 1 and val[0] == '"' and val[-1] == '"':
                val = val[1:-1].replace('""', '"')
            if c:
                o[c] = val
        sortie.append(o)
    return sortie


def ecrire_tsv(chemin, colonnes, lignes):
    def net(v):
        return re.sub(r"[\t\r\n]+", " ", str(v)).strip()
    ecrire(chemin, "\t".join(colonnes) + "\n" + "".join("\t".join(net(o.get(c, "")) for c in colonnes) + "\n" for o in lignes))


class Projet:
    def __init__(self, dossier):
        self.dossier = Path(dossier)
        self.nom = self.dossier.name
        self.donnees = self.dossier / "donnees"
        self.sortie = self.dossier / "site"
        self.controles = self.dossier / "controles"
        self.cache = self.dossier / "cache"
        if not self.dossier.is_dir():
            raise Erreur("Projet introuvable : %s" % self.dossier)

    # ── tableaux ──
    def table(self, nom):
        return lire_tsv(self.donnees / (nom + ".tsv"), TABLES[nom])

    def ecrire_table(self, nom, lignes):
        ecrire_tsv(self.donnees / (nom + ".tsv"), TABLES[nom], lignes)

    def ajouter(self, nom, nouvelles):
        """Ajoute sans doublon ; une ligne de même clé complète les cases vides de l'ancienne. → (ajoutées, complétées)"""
        lignes = self.table(nom)
        index = {tuple(o[c] for c in CLES[nom]): o for o in lignes}
        ajout = complet = 0
        for n in nouvelles:
            k = tuple(n.get(c, "") for c in CLES[nom])
            if k in index:
                vide = [c for c in TABLES[nom] if not index[k][c] and n.get(c)]
                for c in vide:
                    index[k][c] = n[c]
                complet += bool(vide)
            else:
                o = {c: n.get(c, "") for c in TABLES[nom]}
                lignes.append(o)
                index[k] = o
                ajout += 1
        self.ecrire_table(nom, lignes)
        return ajout, complet

    # ── réglages ──
    def site(self):
        s = lire_json(self.donnees / "site.json")
        if s is None:
            raise Erreur("Le projet « %s » n'a pas encore de donnees/site.json (étape 1 du plan)." % self.nom)
        s.setdefault("nom", self.nom)
        s.setdefault("filieres", [{"id": "tous", "nom": "Tous"}])
        s.setdefault("domaines", [])
        s.setdefault("banques", [])
        s.setdefault("types_ressources", TYPES_DEFAUT)
        s.setdefault("polices", "google")
        for i, b in enumerate(s["banques"]):
            b.setdefault("couleur", COULEURS_BANQUES[i % len(COULEURS_BANQUES)])
        return s

    def programmes(self, site=None):
        """{(filiere, domaine): {"officiel": …, "chapitres": […]}} — fichiers donnees/programme/<filiere>--<domaine>.json"""
        site = site or self.site()
        brut = {}
        for f in sorted((self.donnees / "programme").glob("*.json")):
            if "--" in f.stem:
                a, b = f.stem.split("--", 1)
                brut[(a, b)] = lire_json(f)
        for k, v in list(brut.items()):
            if v.get("comme"):
                a, b = v["comme"].split("--", 1)
                if (a, b) not in brut:
                    raise Erreur("programme/%s--%s.json : « comme » renvoie à un fichier absent (%s)" % (k[0], k[1], v["comme"]))
                brut[k] = dict(brut[(a, b)], **({"officiel": v["officiel"]} if v.get("officiel") else {}))
        ordre = [(f["id"], d["id"]) for f in site["filieres"] for d in site["domaines"]]
        return {k: brut[k] for k in ordre if k in brut}

    def json(self, nom, defaut=None):
        return lire_json(self.donnees / nom, defaut)

    def analyses(self):
        sortie = {}
        for f in sorted((self.donnees / "analyses").glob("*.json")):
            m = f.stem.split("--")
            if len(m) == 3:
                sortie[tuple(m)] = lire_json(f)
        return sortie

    # ── état des étapes ──
    def etat(self):
        return lire_json(self.dossier / "etat.json", {"etapes": {}, "journal": []})

    def ecrire_etat(self, e):
        ecrire_json(self.dossier / "etat.json", e)

    # ── documents proposés par l'exploration (mode sans Claude), en attente de validation ──
    def candidats(self):
        return lire_json(self.dossier / "candidats.json", {})

    def ecrire_candidats(self, d):
        ecrire_json(self.dossier / "candidats.json", d)

    def changer_candidats(self, changements):
        """{adresse: {champ: valeur}} : relit le fichier avant d'écrire, car une recherche peut être en cours."""
        with VERROU:
            d = self.candidats()
            for u, x in changements.items():
                d.setdefault(u, {}).update(x)
            self.ecrire_candidats(d)

    def liens(self):
        return lire_json(self.controles / "liens.json", {})


def liste_projets():
    if not PROJETS.is_dir():
        return []
    return sorted(d.name for d in PROJETS.iterdir() if d.is_dir() and not d.name.startswith("."))


def trouver(nom=None):
    """Le projet nommé, ou le seul projet présent. Accepte aussi un chemin."""
    if nom:
        for c in (PROJETS / nom, OUTIL / "exemples" / nom, Path(nom)):
            if c.is_dir():
                return Projet(c)
        raise Erreur("Projet « %s » introuvable. Projets présents : %s" % (nom, ", ".join(liste_projets()) or "aucun"))
    noms = liste_projets()
    if len(noms) == 1:
        return Projet(PROJETS / noms[0])
    raise Erreur("Précise le projet. Projets présents : %s" % (", ".join(noms) or "aucun (commande « nouveau » ou DEMARRER.bat)"))


def dire(*a):
    try:
        print(*a)
    except UnicodeEncodeError:
        sys.stdout.buffer.write((" ".join(str(x) for x in a) + "\n").encode("utf-8", "replace"))
