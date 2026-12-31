"""Le mode sans Claude : un questionnaire dans le navigateur, écran par écran. L'outil propose, l'utilisateur décide.

Chaque écran lit et écrit les mêmes données que le mode avec Claude (projets/<nom>/donnees) : on passe de l'un à l'autre à tout moment.
"""
import concurrent.futures as cf
import datetime
import html
import json
import re
import shutil
import threading
import time
import urllib.parse
from pathlib import Path

from . import liens as mod_liens
from . import programme, suivi, tri
from .classer import Classeur, annee_devinee, nature_devinee, sans_accents
from .domaine import LIMITE, EcranDomaine
from .donnees import NATURES, OUTIL, TYPES_SOURCES, Erreur, couples, ecrire, ecrire_json, lire_json, lire_texte, slug
from .explorer import Exploration
from .lire import page_html, pages_pdf, telecharger
from .regles import hote, url_interdite, verifier

ECRANS = [("domaine", "État des lieux"), ("plan", "Plan"), ("programmes", "Programmes"), ("sites", "Sites"), ("recherche", "Recherche"), ("cours", "Cours"), ("annales", "Annales"),
          ("liens", "Liens"), ("notions", "Vue par notion"), ("analyses", "Analyses"), ("informations", "Informations"), ("outils", "Outils"), ("qcm", "QCM"), ("export", "Export")]
NOMS_TYPES = {"officiel": "Officiel : annales seulement", "universite": "Université, école", "professeur": "Professeur", "video": "Vidéos", "autre": "Autre (revue, association)"}
NOMS_NATURES = {"enonce": "Énoncé", "rapport": "Rapport du jury", "corrige": "Corrigé", "methode": "Méthodes", "info": "Statistiques, informations", "video": "Vidéo", "autre": "Autre"}
COULEURS = ["accent", "green", "petrole", "violet", "gold", "bleu", "rouge"]
TRAVAUX = {}        # travaux en arrière-plan : {(projet, écran): objet}

CSS = """nav{display:flex;flex-wrap:wrap;gap:.35rem;margin:.8rem 0 1.2rem}nav a{border:1px solid var(--b);border-radius:99px;padding:.22rem .75rem;font-size:.86rem;text-decoration:none;color:var(--i);background:var(--c)}
nav a[aria-current]{background:var(--a);border-color:var(--a);color:#fff;font-weight:600}nav a.ok::before{content:'✓ ';color:var(--v)}nav a[aria-current].ok::before{color:#fff}nav b{font-weight:600;margin-left:.3rem;color:var(--a)}nav a[aria-current] b{color:#fff}
main{max-width:960px}a{color:var(--a)}input[type=text],input[type=url],input[type=number],select{font:inherit;padding:.4rem .55rem;border:1px solid var(--b);border-radius:7px;background:var(--p);color:var(--i);max-width:100%}
input[type=text],input[type=url]{width:100%}textarea.g{min-height:15rem;font:.92rem/1.5 Consolas,ui-monospace,monospace}.l{display:grid;grid-template-columns:repeat(auto-fit,minmax(11rem,1fr));gap:.5rem .8rem;align-items:end}
.l label{margin:.2rem 0 0;font-size:.84rem}.c{border-top:1px solid var(--b);padding:.9rem 0}.c:first-of-type{border:0}.c h3{font-size:1rem;margin-bottom:.15rem}.o{display:flex;flex-wrap:wrap;gap:.35rem;margin:.5rem 0}
.o label{display:inline-flex;align-items:center;gap:.4rem;font-weight:400;margin:0;border:1px solid var(--b);border-radius:8px;padding:.28rem .6rem;cursor:pointer;font-size:.92rem;max-width:100%}.o label:has(input:checked){border-color:var(--a);background:color-mix(in srgb,var(--a) 13%,transparent);font-weight:600}
.ok{border-color:var(--v)}.msg{border-left:4px solid var(--v)}.mal{border-left:4px solid var(--a)}.x{font-size:.86rem;color:var(--m);overflow-wrap:anywhere}button.s2,.bt.s2{background:transparent;color:var(--a);border:1px solid var(--a)}
.pied{display:flex;flex-wrap:wrap;gap:.7rem;align-items:center;justify-content:space-between;margin-top:1.2rem}.pied button,.pied .bt{margin:0}table{border-collapse:collapse;width:100%;font-size:.92rem}td,th{text-align:left;border-bottom:1px solid var(--b);padding:.35rem .5rem;vertical-align:top}
details{margin:.6rem 0}summary{cursor:pointer;font-weight:600}.jauge{height:.5rem;border-radius:9px;background:var(--b);overflow:hidden;margin:.6rem 0}.jauge i{display:block;height:100%;background:var(--v)}
@media(max-width:600px){body{padding:1rem .7rem}section{padding:1rem}table,tbody,tr,td{display:block}thead{display:none}td{border:0;padding:.15rem 0}tr{border-bottom:1px solid var(--b);padding:.5rem 0}}"""
JS = """<script>if(window.SAISI)document.querySelectorAll('form').forEach(function(f){var ok=true;f.querySelectorAll('input[type=hidden]').forEach(function(h){var n=h.name;if(n!=='jeton'&&n!=='action'&&(!SAISI[n]||SAISI[n].indexOf(h.value)<0))ok=false;});
if(ok&&f.elements.action&&SAISI.action){var a=f.querySelector('input[name=action]');ok=!a||SAISI.action.indexOf(a.value)>=0;}if(!ok)return;
[].forEach.call(f.elements,function(c){var v=SAISI[c.name];if(!v||c.type==='hidden'||c.tagName==='BUTTON')return;if(c.type==='radio'||c.type==='checkbox')c.checked=v.indexOf(c.value)>=0;else c.value=v[v.length-1];});});
document.addEventListener('change',function(e){var t=e.target;if(t.dataset.coche){var r=document.getElementById(t.dataset.coche);if(r&&t.value){r.checked=true;r.value=t.value;}}});
document.addEventListener('submit',function(e){var b=e.submitter;if(b)setTimeout(function(){b.disabled=true;b.textContent='…';},10);});</script>"""


def e(s):
    return html.escape(str(s), quote=True)


# ── petits éléments de formulaire ──
def choix(nom, opts, sel="", vide=None, extra=""):
    o = '<option value="">%s</option>' % e(vide) if vide is not None else ""
    return '<select name="%s"%s>%s%s</select>' % (e(nom), extra, o, "".join('<option value="%s"%s>%s</option>' % (e(k), " selected" if k == sel else "", e(v)) for k, v in opts))


def texte(nom, v="", aide="", typ="text", extra=""):
    return '<input type="%s" name="%s" value="%s" placeholder="%s"%s>' % (typ, e(nom), e(v), e(aide), extra)


def zone(nom, v="", aide="", haut=False):
    return '<textarea name="%s" placeholder="%s"%s>%s</textarea>' % (e(nom), e(aide), ' class="g"' if haut else "", e(v))


def radio(nom, v, lib, coche=False, ident=""):
    return '<label><input type="radio" name="%s" value="%s"%s%s> %s</label>' % (e(nom), e(v), " checked" if coche else "", ' id="%s"' % ident if ident else "", lib)


def form(corps, bouton="Enregistrer et continuer", action="", second=""):
    return '<form method="post"><input type="hidden" name="jeton" value="@@JETON@@"><input type="hidden" name="action" value="%s">%s<div class="pied"><button>%s</button>%s</div></form>' % (e(action), corps, e(bouton), second)


def section(titre, corps, cl=""):
    return '<section class="%s">%s%s</section>' % (cl, "<h2>%s</h2>" % titre if titre else "", corps)


def court(t, n=60):
    t = " ".join(str(t).split())
    return t if len(t) <= n else t[:n - 1].rpartition(" ")[0].rstrip(" ,;:–-") + "…"


def lignes(t):
    return [x.strip() for x in t.replace("\r", "").split("\n") if x.strip()]


def cases(x):
    return [c.strip() for c in x.split("|")]


# ── catalogue : points de départ fournis avec l'outil ──
def catalogues():
    """[(identifiant, nom, dossier)] : catalogue/<id>/ et exemples/<id>/"""
    out = []
    for base in ("catalogue", "exemples"):
        d = OUTIL / base
        for x in sorted(d.iterdir()) if d.is_dir() else []:
            if (x / "donnees" / "site.json").exists():
                c = lire_json(x / "catalogue.json", {})
                out.append((x.name, c.get("nom") or lire_json(x / "donnees" / "site.json", {}).get("nom", x.name), x, c.get("note", "")))
    return out


def depuis_catalogue(projet, ident, avec_liens=True):
    d = next((x[2] for x in catalogues() if x[0] == ident), None)
    if not d:
        raise Erreur("Catalogue inconnu : %s" % ident)
    sans = set() if avec_liens else {"ressources.tsv", "epreuves.tsv", "documents.tsv", "concordances.tsv", "volets.json", "analyses", "qcm", "labos"}
    for x in (d / "donnees").iterdir():
        if x.name in sans or x.name == "adresses.json":
            continue
        if x.is_dir():
            shutil.copytree(x, projet.donnees / x.name, dirs_exist_ok=True)
        else:
            shutil.copy2(x, projet.donnees / x.name)


class Ecrans(EcranDomaine):
    def __init__(self, projet):
        self.p = projet
        self.site = projet.site() if (projet.donnees / "site.json").exists() else None

    # ── aides ──
    def progs(self):
        return self.p.programmes(self.site) if self.site else {}

    def libelles(self):
        """{identifiant: « matière · chapitre › notion »}"""
        out, court_d = {}, {d["id"]: d.get("court") or d["nom"] for d in self.site["domaines"]}
        for (f, d), p in self.progs().items():
            for c in p["chapitres"]:
                out.setdefault(c["id"], "%s · %s%s" % (court_d.get(d, d), c["num"] + " " if c.get("num") else "", c["titre"]))
                for n in c.get("notions", []):
                    out.setdefault(n["id"], "%s › %s" % (c["titre"], n["titre"]))
        return out

    def tous_chapitres(self, notions=True):
        out, vus = [], set()
        court_d = {d["id"]: d.get("court") or d["nom"] for d in self.site["domaines"]}
        for (f, d), p in self.progs().items():
            for c in p["chapitres"]:
                if c["id"] in vus:
                    continue
                vus.add(c["id"])
                out.append((c["id"], "%s · %s %s" % (court_d.get(d, d), c.get("num", ""), c["titre"])))
                if notions:
                    out += [(n["id"], "      › " + n["titre"]) for n in c.get("notions", [])]
        return out

    def attente(self, genre):
        return [(u, x) for u, x in self.p.candidats().items() if not x["etat"] and x["genre"] == genre]

    def comptes(self):
        """Pour la barre : {écran: (fait ?, nombre en attente)}"""
        c = {k: (False, 0) for k, _ in ECRANS}
        if not self.site:
            return c
        progs, src, res = self.progs(), self.p.table("sources"), self.p.table("ressources")
        paires = len(couples(self.site))
        eps = [o for o in self.p.table("epreuves") if o["vue"] == "ecrits"]
        conc = {o["epreuve"] for o in self.p.table("concordances")} | set(self.p.etat().get("sans_notion", [])) | set(self.p.etat().get("sans_notion_auto", []))
        c["domaine"] = (bool(self.audit()), 0)
        c["plan"] = (bool(self.site["domaines"]), 0)
        c["programmes"] = (bool(progs) and len(progs) == paires and all(p["chapitres"] for p in progs.values()), paires - len(progs))
        c["sites"] = (bool(src), 0)
        a, b = len(self.attente("cours")), len(self.attente("annale"))
        c["recherche"] = (bool(self.p.candidats()) or bool(res), 0)
        c["cours"], c["annales"] = (bool(res) and not a, a), (bool(eps) and not b, b)
        c["liens"] = ((self.p.controles / "liens.json").exists(), 0)
        n = sum(1 for o in eps if o["id"] not in conc)
        c["notions"] = (bool(eps) and not n, n)
        c["analyses"] = (any((self.p.donnees / "analyses").glob("*.json")), 0)
        c["informations"] = (any((self.p.donnees / "infos").glob("*.md")) or bool(self.p.table("calendrier")), 0)
        c["outils"] = (any((self.p.donnees / "labos").glob("*.json")), 0)
        c["qcm"] = (any((self.p.donnees / "qcm").glob("*.txt")), 0)
        c["export"] = (any((self.p.dossier / "export").glob("*.zip")), 0)
        return c

    def suivant(self):
        """Le premier écran qui attend quelque chose."""
        cp = self.comptes()
        return next((k for k, _ in ECRANS if k not in ("analyses", "outils", "qcm", "informations") and (not self.site or k != "domaine") and not cp[k][0]), "export")

    def cadre(self, ecran, corps, msg="", mal=False, relance=0):
        cp = self.comptes()
        base = "/p/%s/" % urllib.parse.quote(self.p.nom)
        nav = "".join('<a href="%s%s"%s%s>%s%s</a>' % (base, k, ' aria-current="page"' if k == ecran else "", ' class="ok"' if cp[k][0] else "", e(n), "<b>%d</b>" % cp[k][1] if cp[k][1] else "") for k, n in ECRANS)
        i = [k for k, _ in ECRANS].index(ecran)
        suite = '<a class="bt s2" href="%s%s">%s →</a>' % (base, ECRANS[i + 1][0], e(ECRANS[i + 1][1])) if i + 1 < len(ECRANS) and self.site else ""
        avant = '<a class="bt s2" href="%s%s">← %s</a>' % (base, ECRANS[i - 1][0], e(ECRANS[i - 1][1])) if i else ""
        titre = self.site["nom"] if self.site else self.p.nom
        voir = ' · <a href="%svoir" target="_blank">voir le site</a>' % base if self.site else ""
        tete = '<meta http-equiv="refresh" content="%d">' % relance if relance else ""
        return (tete + "<style>" + CSS + "</style>" + '<p class="x"><a href="/">Tous les sites</a> · <b>%s</b>%s</p><nav>%s</nav>%s%s<div class="pied">%s%s</div>%s'
                % (e(titre), voir, nav, '<section class="%s">%s</section>' % ("mal" if mal else "msg", msg) if msg else "", corps, avant or "<span></span>", suite, JS))

    # ═════ 1. Plan ═════
    def get_plan(self, q):
        s = self.site
        if not s:
            c = catalogues()
            depart = lire_texte(self.p.dossier / "depart.txt") if (self.p.dossier / "depart.txt").exists() else ""
            dom = (re.search(r"domaines : (.*)", depart) or [None, ""])[1]
            ban = (re.search(r"concours : (.*)", depart) or [None, ""])[1]
            out = ""
            if c:
                out += section("Partir d'un catalogue", "<p>Un catalogue donne tout de suite les matières, les programmes officiels et les sites déjà vérifiés ; on le modifie ensuite librement.</p>" + form(
                    '<div class="o">%s</div><label style="font-weight:400"><input type="checkbox" name="avec" value="1" checked> reprendre aussi ses liens, ses annales et ses outils</label>' % "".join(
                        radio("cat", k, "<b>%s</b>%s" % (e(n), " — " + e(t) if t else ""), i == 0) for i, (k, n, _, t) in enumerate(c)), "Partir de ce catalogue", "catalogue"))
            return out + self.form_plan({"nom": court(dom, 40), "filieres": [{"id": "", "nom": "Toutes les années", "court": ""}], "domaines": [{"id": "", "nom": x.strip(), "court": ""} for x in re.split(r"[;,]", dom) if x.strip()],
                                         "banques": [{"id": "", "nom": x.strip(), "site": ""} for x in re.split(r"[;,]", ban) if x.strip() and x.strip() != "à proposer"],
                                         "types_ressources": [{"nom": x} for x in ("Cours", "Exercices", "Fiches", "Articles", "Vidéos")], "textes": {}}, "Ou partir de zéro")
        return self.form_plan(s, "Le plan du site")

    def form_plan(self, s, titre):
        par = {f["id"]: f for f in s["filieres"]}
        fl = "\n".join(" | ".join([f["nom"], f.get("court", "")] + [par[i].get("court") or par[i]["nom"] for i in f.get("inclut", []) if i in par]) for f in s["filieres"])
        dl = "\n".join(" | ".join([d["nom"], d.get("court", "")]) for d in s["domaines"])
        bl = "\n".join(" | ".join([b["nom"], b.get("site", "")]) for b in s["banques"])
        tl = "\n".join(t["nom"] for t in s["types_ressources"])
        return section(titre, form(
            '<label>Nom du site</label>%s<label>Titre de la page d\'accueil</label>%s'
            '<label>Années ou parcours <span class="x">— un par ligne : nom | abréviation | abréviation de l\'année reprise</span></label>%s'
            '<label>Matières <span class="x">— une par ligne : nom | abréviation</span></label>%s'
            '<label>Concours ou banques d\'épreuves <span class="x">— un par ligne : nom | adresse officielle (https)</span></label>%s'
            '<label>Types de documents <span class="x">— un par ligne ; l\'outil ajoute lui-même ceux qu\'il rencontre</span></label>%s'
            '<label>Adresse future du site <span class="x">— facultatif, en https ; sert au plan du site pour les moteurs de recherche</span></label>%s'
            '<label style="font-weight:400"><input type="checkbox" name="systeme" value="1"%s> polices de caractères de l\'ordinateur (sans cela, elles viennent de Google)</label>'
            '<label style="font-weight:400"><input type="checkbox" name="onglet" value="1"%s> toujours ouvrir les documents dans un nouvel onglet (sans cela, sur ordinateur, ils s\'affichent à droite de la page quand leur site l\'autorise)</label>' % (
                texte("nom", s.get("nom", ""), "Prépa ECG — économie et géopolitique"), texte("accueil", html.unescape(re.sub("<[^>]+>", "", s.get("textes", {}).get("accueil_titre", ""))), "Concours des écoles de commerce"),
                zone("filieres", fl, "ECG, 1re année | ECG 1\nECG, 2e année | ECG 2 | ECG 1"), zone("domaines", dl, "Économie, sociologie et histoire | ESH"),
                zone("banques", bl, "BCE | https://www.concours-bce.com/"), zone("types", tl), texte("adresse", s.get("adresse", ""), "https://…", "url"), " checked" if s.get("polices") == "systeme" else "", " checked" if s.get("affichage") == "onglet" else ""), "Enregistrer le plan", "plan"))

    def post_plan(self, q):
        if q["action"] == "catalogue":
            depuis_catalogue(self.p, q.get("cat", ""), bool(q.get("avec")))
            return "programmes", "Catalogue repris. Vérifier les programmes, puis les sites."
        s = dict(self.site or {"textes": {}, "polices": "google"})
        if not lignes(q.get("domaines", "")):
            raise Erreur("Il faut au moins une matière.")
        s["nom"] = q.get("nom", "").strip() or self.p.nom
        s.setdefault("textes", {})
        if q.get("accueil", "").strip() and q["accueil"].strip() != html.unescape(re.sub("<[^>]+>", "", s["textes"].get("accueil_titre", ""))):
            s["textes"]["accueil_titre"] = html.escape(q["accueil"].strip(), quote=False)
        s["adresse"] = q.get("adresse", "").strip().rstrip("/")
        if s["adresse"] and not re.fullmatch(r"https://[\w.-]+\.\w+(/[\w./-]*)?", s["adresse"]):
            raise Erreur("Adresse du site à corriger (https://…) : %s" % s["adresse"])
        s["polices"] = "systeme" if q.get("systeme") else "google"
        s["affichage"] = "onglet" if q.get("onglet") else "cote"

        def refaire(cle, texte_, champs, defaut):
            avant, pris, out = {x["nom"]: x for x in s.get(cle, [])}, set(), []
            avant.update({x["court"]: x for x in s.get(cle, []) if x.get("court")})
            for i, li in enumerate(lignes(texte_)):
                c = cases(li)
                o = dict(avant.get(c[0]) or (avant.get(c[1]) if len(c) > 1 and c[1] else None) or defaut(i))
                o["nom"] = c[0]
                for k, v in zip(champs, c[1:]):
                    if v:
                        o[k] = v
                    else:
                        o.pop(k, None)
                if not o.get("id"):
                    o["id"] = re.sub(r"[^A-Za-z0-9]", "", sans_accents(o.get("court") or c[0]))[:14].upper() or "X%d" % (i + 1)
                while o["id"] in pris:
                    o["id"] += "2"
                pris.add(o["id"])
                out.append((o, c))
            return out
        fil = refaire("filieres", q.get("filieres", "") or "Toutes les années", ["court"], lambda i: {})
        par = {f.get("court") or f["nom"]: f["id"] for f, _ in fil}
        for f, c in fil:
            f.pop("inclut", None)
            inc = [par[x] for x in c[2:] if x in par and par[x] != f["id"]]
            if inc:
                f["inclut"] = inc
        s["filieres"] = [f for f, _ in fil]
        s["domaines"] = [d for d, _ in refaire("domaines", q["domaines"], ["court"], lambda i: {})]
        bq = [b for b, _ in refaire("banques", q.get("banques", ""), ["site"], lambda i: {"officiel": True})]
        for b in bq:
            if b.get("site") and url_interdite(b["site"]):
                raise Erreur("%s : %s (%s)" % (b["nom"], url_interdite(b["site"]), b["site"]))
        s["banques"] = bq
        ty = [t for t, _ in refaire("types_ressources", q.get("types", "") or "Cours", [], lambda i: {"couleur": COULEURS[i % len(COULEURS)]})]
        for t in ty:
            t["id"] = t["id"].lower() if not any(x["id"] == t["id"] for x in s.get("types_ressources", [])) else t["id"]
        s["types_ressources"] = ty
        if s.get("filiere_annales") not in {f["id"] for f in s["filieres"]}:
            s["filiere_annales"] = s["filieres"][-1]["id"]
        ecrire_json(self.p.donnees / "site.json", s)
        # les banques sont aussi des sites à explorer
        self.p.ajouter("sources", [{"id": slug(b["id"]), "nom": b["nom"], "url": b["site"], "type": "officiel", "hotes": hote(b["site"])} for b in bq if b.get("site") and not any(hote(b["site"]) in o["hotes"].split() for o in self.p.table("sources"))])
        return "programmes", "Plan enregistré."

    # ═════ 2. Programmes ═════
    def get_programmes(self, q, propose=None):
        progs, out = self.progs(), ""
        brut = {(f["id"], d["id"]): lire_json(self.p.donnees / "programme" / ("%s--%s.json" % (f["id"], d["id"])), {}) for f in self.site["filieres"] for d in self.site["domaines"]}
        for f in self.site["filieres"]:
            for d in self.site["domaines"]:
                k = "%s--%s" % (f["id"], d["id"])
                if (f["id"], d["id"]) not in couples(self.site):
                    continue
                o = brut[(f["id"], d["id"])]
                txt = propose[1] if propose and propose[0] == k else programme.ecrire_plan(progs.get((f["id"], d["id"])) if not o.get("comme") else None)
                n = len(progs.get((f["id"], d["id"]), {}).get("chapitres", []))
                autres = [("%s--%s" % a, "%s · %s" % (next(x["nom"] for x in self.site["filieres"] if x["id"] == a[0]), d["nom"])) for a in brut if a[1] == d["id"] and a[0] != f["id"] and brut[a].get("chapitres")]
                tete = "%s · %s <span class=\"x\">%s</span>" % (e(f["nom"]), e(d["nom"]), "%d chapitres" % n if n else "à remplir")
                corps = form(
                    '<input type="hidden" name="cle" value="%s"><div class="l"><div><label>Adresse du programme officiel</label>%s</div><div><label>Pages du PDF <span class="x">(ex. 12-18)</span></label>%s</div></div>'
                    '<label>Plan <span class="x">— « # » devant une partie, rien devant un chapitre, « - » devant une notion</span></label>%s%s'
                    % (k, texte("url", propose[2] if propose and propose[0] == k else o.get("officiel", {}).get("url", ""), "https://….pdf", "url"), texte("pages", propose[3] if propose and propose[0] == k else ""),
                       zone("plan", txt, "# Module 1\n1.1 Les fondements de l'économie\n- Les acteurs\n- La monnaie", True),
                       "<label>Ou reprendre le programme de</label>" + choix("comme", autres, o.get("comme", ""), "—") if autres else ""),
                    "Enregistrer ce programme", "prog", '<button class="s2" name="action" value="lire">Proposer un plan d\'après le PDF</button>')
                replie = len(brut) > 4 and not (propose and propose[0] == k)
                out += "<details><summary>%s</summary>%s</details>" % (tete, section("", corps)) if replie else section(tete, corps)
        return '<p>Le plan de chaque matière, chapitre par chapitre. L\'outil peut en proposer un d\'après le PDF officiel : <b>toujours le relire</b>, la lecture automatique se trompe souvent.</p>' + out

    def post_programmes(self, q):
        k = q["cle"]
        f, d = k.split("--", 1)
        if f not in {x["id"] for x in self.site["filieres"]} or d not in {x["id"] for x in self.site["domaines"]}:
            raise Erreur("Programme inconnu.")
        ch = self.p.donnees / "programme" / (k + ".json")
        url = q.get("url", "").strip()
        if url and url_interdite(url):
            raise Erreur("Programme officiel : %s" % url_interdite(url))
        pg = re.match(r"(\d+)(?:\s*-\s*(\d+))?", q.get("pages", ""))
        if not pg and "#page=" in url:
            pg = re.search(r"#page=(\d+)", url)
        a, b = (int(pg.group(1)), int(pg.group(2)) if pg.lastindex and pg.lastindex > 1 and pg.group(2) else None) if pg else (1, None)

        def du_pdf():
            fic, typ = telecharger(url)
            if typ == "pdf":
                return pages_pdf(fic)
            return [page_html(fic, url)[0]]
        if q["action"] == "lire":
            if not url:
                raise Erreur("Indiquer d'abord l'adresse du programme officiel.")
            L = du_pdf()
            plan = programme.extraire(L, a, b or min(len(L), a + 25))
            if not plan:
                raise Erreur("Aucun plan reconnu dans ce document (%d pages) : le recopier dans la zone « Plan »." % len(L))
            return self.get_programmes(q, (k, plan, url, q.get("pages", ""))), "Plan proposé d'après le document : à corriger, puis à enregistrer."
        if q.get("comme"):
            ecrire_json(ch, dict({"comme": q["comme"]}, **({"officiel": {"url": url, "titre": "Programme officiel"}} if url else {})))
            return "programmes", "Programme repris."
        ancien = lire_json(ch, {})
        chap = programme.lire_plan(q.get("plan", ""), programme.prefixe(f, d), ancien)
        if not chap:
            raise Erreur("Le plan est vide.")
        msg = ""
        if url and not all(c.get("mots") for c in chap):
            try:
                L = du_pdf()
                n = programme.enrichir(chap, "\n".join(L[a - 1:b or a + 25]))
                msg = " %d chapitres sur %d retrouvés dans le document : le tri en tiendra compte." % (n, len(chap))
            except Exception:
                msg = " Le document officiel n'a pas pu être lu."
        url += "#page=%d" % a if a > 1 and "#" not in url else ""
        off = ancien.get("officiel", {})
        ecrire_json(ch, {"officiel": (off if off.get("url") == url else {"url": url, "titre": "Programme officiel"}) if url else {}, "chapitres": chap})
        return "programmes", "Programme enregistré : %d chapitres, %d notions.%s" % (len(chap), sum(len(c["notions"]) for c in chap), msg)

    # ═════ 3. Sites ═════
    def get_sites(self, q):
        L, res = self.p.table("sources"), {}
        for t in ("ressources", "documents"):
            for o in self.p.table(t):
                res[o["source"]] = res.get(o["source"], 0) + 1
        tab = "".join('<tr><td>%d. <b>%s</b><br><a class="x" href="%s" target="_blank" rel="noopener">%s</a></td><td>%s</td><td>%s</td><td><label style="margin:0;font-weight:400"><input type="checkbox" name="retirer" value="%s"%s> retirer</label></td></tr>' % (
            n, e(o["nom"]), e(o["url"]), e(hote(o["url"])), choix("type:" + o["id"], list(NOMS_TYPES.items()), o["type"]), "%d lien(s)" % res.get(o["id"], 0), e(o["id"]), " disabled" if res.get(o["id"]) else "") for n, o in enumerate(L, 1))
        sug = [(k, n, s) for k, n, d, _ in catalogues() for s in self.sources_de(d) if not any(hote(s["url"]) == hote(o["url"]) for o in L)]
        out = '<p>Par ordre d\'importance. Pour revoir la liste proposée : <a href="domaine#sites">État des lieux</a>.</p>' if self.audit() else ""
        out += section("Les sites retenus (%d)" % len(L), form("<table><tbody>%s</tbody></table>" % tab, "Enregistrer", "maj")) if L else ""
        out += section("Ajouter des sites", "<p>Les meilleurs sites, dans l'ordre : sites officiels des examens et des concours, universités et écoles, académies, sites de professeurs, revues. Coller l'adresse de la page qui <b>liste</b> les documents plutôt que l'accueil.</p>" + form(
            '<label>Adresses <span class="x">— une par ligne, en https</span></label>%s<label>Nature de ces sites</label>%s' % (zone("urls", "", "https://www.univ-exemple.fr/cours-de-droit"), choix("type", list(NOMS_TYPES.items()), "universite")), "Vérifier et ajouter", "ajout"))
        if sug:
            out += "<details><summary>Sites des catalogues (%d)</summary>%s</details>" % (len(sug), section("", form('<div class="o">%s</div>' % "".join(
                '<label><input type="checkbox" name="sug" value="%s|%s"> %s <span class="x">(%s)</span></label>' % (e(k), e(s["id"]), e(s["nom"]), e(n)) for k, n, s in sug), "Ajouter les sites cochés", "suggestion")))
        mots = " ".join(d["nom"] for d in self.site["domaines"])[:80]
        out += '<p class="x">Pour en trouver d\'autres, chercher dans son navigateur : « cours %s pdf site:univ-*.fr », « rapport du jury %s », « TD corrigé » et le nom d\'un chapitre. L\'outil ne cherche pas lui-même : les moteurs de recherche l\'interdisent aux programmes.</p>' % (e(mots.lower()), e(", ".join(b["nom"] for b in self.site["banques"][:2])))
        return out

    @staticmethod
    def sources_de(d):
        from .donnees import TABLES, lire_tsv
        return [o for o in lire_tsv(Path(d) / "donnees" / "sources.tsv", TABLES["sources"]) if o["url"]]

    def post_sites(self, q):
        if q["action"] == "maj":
            L = []
            for o in self.p.table("sources"):
                if o["id"] in q.multi("retirer"):
                    continue
                if q.get("type:" + o["id"]) in TYPES_SOURCES:
                    o["type"] = q["type:" + o["id"]]
                L.append(o)
            self.p.ecrire_table("sources", L)
            return "sites", "Sites enregistrés."
        if q["action"] == "suggestion":
            par = {k: d for k, _, d, _ in catalogues()}
            n = 0
            for x in q.multi("sug"):
                k, _, i = x.partition("|")
                n += self.p.ajouter("sources", [s for s in self.sources_de(par[k]) if s["id"] == i])[0] if k in par else 0
            return "sites", "%d site(s) ajouté(s)." % n
        bons, mauvais = [], []
        pris = {o["id"] for o in self.p.table("sources")}

        def essai(u):
            r = url_interdite(u)
            return u, {"verdict": r} if r else mod_liens.juger(u)
        L = list(dict.fromkeys(lignes(q.get("urls", ""))))[:30]
        with cf.ThreadPoolExecutor(max_workers=6) as ex:
            for u, r in ex.map(essai, L):
                if r["verdict"] not in ("ok", "refuse"):
                    mauvais.append("%s : %s" % (u, {"casse": "page introuvable", "panne": "le site ne répond pas", "connexion": "page derrière une connexion", "http": "renvoie vers une page en http"}.get(r["verdict"], r["verdict"])))
                    continue
                h = hote(u)
                i = slug(h.split(".")[-2] if h.count(".") else h, 14)
                while i in pris:
                    i += "2"
                pris.add(i)
                nom = re.split(r" [|–—·-] ", r.get("titre", ""))[-1].strip(" -–—|·»«")
                bons.append({"id": i, "nom": court(nom, 50) if 3 < len(nom) < 60 else h, "url": u, "type": q.get("type") if q.get("type") in TYPES_SOURCES else "autre", "hotes": h})
        n, _ = self.p.ajouter("sources", bons)
        return "sites", "%d site(s) ajouté(s).%s" % (n, " Écarté(s) : " + " ; ".join(mauvais) if mauvais else "")

    # ═════ 4. Recherche ═════
    def get_recherche(self, q):
        t = TRAVAUX.get((self.p.nom, "recherche"))
        if t and not t.fini:
            noms = {s["id"]: s["nom"] for s in t.sources}
            finis = sum(1 for i in noms if t.journal.get(i, "").startswith("terminé"))
            if t.tri:
                return section("Tri des documents", "<p>%s…</p><p class=\"x\">%d documents trouvés sur %d sites. Les cas nets sont rangés d'office, les documents sans rapport écartés.</p>" % (e(t.tri.etape), t.nb, len(noms)))
            return section("Recherche en cours — %d document(s) trouvé(s), %d site(s) sur %d, %d min %02d s" % ((t.nb, finis, len(noms)) + divmod(int(time.time() - t.debut), 60)),
                           '<div class="jauge"><i style="width:%d%%"></i></div><p>%s Cette page se met à jour seule.</p>' % (100 * finis / max(1, len(noms)), "Le tri suivra, sans rien vous demander." if t.trier else "") + form("", "Arrêter la recherche", "arret")
                           + "<details><summary>Site par site</summary><table><tbody>%s</tbody></table></details>" % "".join("<tr><td><b>%s</b></td><td>%s</td></tr>" % (e(noms[i]), e(t.journal.get(i, "en attente"))) for i in noms))
        out = ""
        if t and t.journal:
            b = t.tri.bilan if t.tri else {}
            if t.tri:
                out += section("Recherche et tri terminés", "<table><tbody>%s</tbody></table><p><a class=\"bt\" href=\"%s\">%s</a></p>" % ("".join("<tr><td>%s</td><td><b>%d</b></td></tr>" % (n, v) for n, v in (
                    ("Documents trouvés", t.nb), ("Cours et fiches rangés d'office", b["cours"]), ("Annales rangées d'office", b["annales"]), ("Peu sûrs, laissés hors du site (à décider)", b["reserve"]), ("Écartés (récupérables)", b["ecartes"]), ("Questions à vous poser", b["questions"]))),
                    "cours" if b["questions"] else "voir", "Répondre aux questions" if b["questions"] else "Voir le site"), "ok")
                if b["cours"] + b["annales"] < 15 and len(self.p.table("ressources")) + len(self.p.table("documents")) < 30:
                    out += section("Trop peu de documents pour une plateforme", "<p>%s Pour ce domaine, les sites explorés n'en publient presque pas : ajouter des <a href=\"sites\">sites</a> que vous connaissez, ou renoncer.</p>" % LIMITE, "err")
            out += "<details><summary>Site par site</summary>%s</details>" % section("", "<table><tbody>%s</tbody></table>" % "".join("<tr><td><b>%s</b></td><td>%s</td></tr>" % (e(s["nom"]), e(t.journal.get(s["id"], "—"))) for s in t.sources))
        src = [o for o in self.p.table("sources") if o["type"] != "video"]
        if not src:
            return section("", '<p>Aucun site à explorer : <a href="sites">en ajouter</a>.</p>')
        if not self.progs():
            return section("", '<p>Remplir d\'abord les <a href="programmes">programmes</a> : c\'est d\'après eux que les documents sont reconnus.</p>')
        out += section("Explorer les sites", "<p>L'outil parcourt chaque site, page après page, lit les documents et garde ceux qui ressemblent au programme. Il respecte les consignes que chaque site donne aux robots et attend plus d'une seconde entre deux pages.</p>" + form(
            '<div class="o">%s</div><label>Pages lues au plus par site</label>%s' % ("".join('<label><input type="checkbox" name="s" value="%s" checked> %s</label>' % (e(o["id"]), e(o["nom"])) for o in src),
                                                                                     choix("limite", [("20", "20 — un aperçu (1 min)"), ("40", "40 — normal (2 min)"), ("100", "100 — approfondi (5 min)"), ("250", "250 — complet (12 min)")], "40") + '<label style="font-weight:400"><input type="checkbox" name="trier" value="1" checked> trier ensuite automatiquement</label>'), "Chercher et trier", "go"))
        coller = lambda b: form("<label>Adresses des documents choisis <span class=\"x\">— une par ligne ; un titre peut la précéder</span></label>%s" % zone("urls", "", "Droit des contrats, cours complet | https://….pdf"), b, "docs")
        fermes = [s for s in src if s["id"] in self.p.etat().get("fermes", [])]
        if fermes:
            out += section("Sites fermés aux robots (%d)" % len(fermes), "<p>Ces sites refusent d'être lus par un programme. Les ouvrir soi-même, y choisir les documents utiles, coller leurs adresses dessous : l'outil proposera un chapitre pour chacun. Rien n'y oblige.</p><table><tbody>%s</tbody></table>" % "".join(
                '<tr><td><a href="%s" target="_blank" rel="noopener">%s</a></td><td class="x">%s</td></tr>' % (e(s["url"]), e(s["nom"]), e({"officiel": "annales", "universite": "université, école"}.get(s["type"], "cours, articles"))) for s in fermes) + coller("Proposer un classement"))
        else:
            out += section("Ajouter des documents précis", coller("Lire et proposer un classement"))
        return out

    def post_recherche(self, q):
        cle = (self.p.nom, "recherche")
        if q["action"] == "arret":
            if cle in TRAVAUX:
                TRAVAUX[cle].arret = True
            return "recherche", "Arrêt demandé : les pages en cours se terminent."
        if q["action"] == "docs":
            x = Exploration(self.p, limite=0)
            bons, mal, lus = 0, [], []
            for ligne in lignes(q.get("urls", ""))[:40]:
                m = re.match(r"(.*?)[\s|;:–—-]*(https?://\S+)\s*$", ligne)
                dit, u = (m.group(1).strip(), m.group(2)) if m else ("", ligne)
                r = url_interdite(u)
                try:
                    if r:
                        raise Erreur(r)
                    nomf = re.sub(r"\.\w{3,4}$", "", re.sub(r"[-_+]+", " ", urllib.parse.unquote(u.rstrip("/").rsplit("/", 1)[-1])))
                    try:
                        f, typ = telecharger(u)
                        tx = " ".join(pages_pdf(f)[:3]) if typ == "pdf" else page_html(f, u)[0]
                        titre = dit or (x.titre_pdf(tx) if typ == "pdf" else x.titre(f)) or nomf
                    except Erreur:      # site fermé aux robots : le titre seul, si le lien existe bien
                        if mod_liens.juger(u)["verdict"] not in ("ok", "refuse"):
                            raise
                        tx, typ, titre = "", "pdf" if u.lower().endswith(".pdf") else "html", dit or nomf
                    if u in x.cand and x.cand[u]["etat"] == "pris":
                        raise Erreur("déjà sur le site")
                    s = next((o for o in self.p.table("sources") if hote(u) in o["hotes"].split()), None)
                    if not s:
                        h = hote(u)
                        s = {"id": slug(h.split(".")[-2] if h.count(".") else h, 14), "nom": h, "url": "https://" + urllib.parse.urlsplit(u).netloc, "type": "autre", "hotes": h}
                        self.p.ajouter("sources", [s])
                    tc = " ".join(tx.split())
                    x.cand[u] = {"titre": titre, "lien": "", "texte": tc[:1800], "source": s["id"], "genre": "annale" if s["type"] == "officiel" and nature_devinee(u, titre) else "cours", "doc": typ, "pages": 0,
                                 "notes": x.cl.noter(titre, tc[:5000])[:4], "type": "", "nature": nature_devinee(u, titre), "annee": annee_devinee(u, titre), "etat": "", "le": datetime.date.today().isoformat()}
                    from .classer import type_devine
                    x.cand[u]["type"] = type_devine(u, titre, x.types)
                    x.cand[u]["avis"] = "doute"      # choisi à la main : jamais écarté d'office, l'outil demande seulement où le ranger
                    if x.cand[u]["genre"] == "cours":
                        x.cand[u]["cibles"] = list(x.trieur.cours(u, x.cand[u])[1])
                    lus.append(u)
                    bons += 1
                except Erreur as err:
                    mal.append("%s : %s" % (u, err))
            C = self.p.candidats()
            C.update({u: x.cand[u] for u in lus})
            self.p.ecrire_candidats(C)
            vers = "recherche" if not bons else "annales" if all(x.cand[u]["genre"] == "annale" for u in lus) else "cours"
            return vers, "%d document(s) à ranger.%s" % (bons, " Écarté(s) : " + " ; ".join(mal) if mal else "")
        if cle in TRAVAUX and not TRAVAUX[cle].fini:
            return "recherche", "Une recherche est déjà en cours."
        x = Exploration(self.p, set(q.multi("s")), int(q.get("limite") or 40), trier=bool(q.get("trier")))
        if not x.sources:
            raise Erreur("Cocher au moins un site.")
        TRAVAUX[cle] = x.lancer()
        return "recherche", ""

    # ═════ 5. Trier les cours ═════
    PAR_ECRAN = 8

    def bandeau_tri(self, genre):
        """Ce que l'outil a fait seul, et de quoi le défaire."""
        t = TRAVAUX.get((self.p.nom, "tri"))
        if t and not t.fini:
            return section("Tri en cours", "<p>%s…</p>" % e(t.etape)), True
        C = {u: x for u, x in self.p.candidats().items() if x["genre"] == genre}
        pris = [(u, x) for u, x in C.items() if x["etat"] == "pris" and x.get("auto")]
        peu = sorted(((u, x) for u, x in C.items() if x["etat"] == "rejet" and x.get("avis") == "reserve" and x.get("cibles")), key=lambda y: -(y[1]["notes"][0][1] if y[1].get("notes") else 0))
        ote = [(u, x) for u, x in C.items() if x["etat"] == "rejet" and x.get("avis") != "reserve"]
        neufs = sum(1 for x in C.values() if not x["etat"] and not x.get("avis"))
        out = ""
        if neufs:
            out += section("%d document(s) pas encore triés" % neufs, "<p>L'outil range seul ceux dont il est sûr, écarte ceux qui sont sans rapport, et ne demande que le reste.</p>" + form("", "Trier automatiquement", "auto"))
        if not (pris or ote or peu):
            return out, False
        lib, src = self.libelles(), {o["id"]: o["nom"] for o in self.p.table("sources")}
        if genre == "cours":
            ou = {o["url"]: (lib.get(o["cible"].split()[0], o["cible"]), o["libelle"]) for o in self.p.table("ressources")}
        else:
            eps = {o["id"]: o for o in self.p.table("epreuves")}
            ou = {o["url"]: ("%s %s" % (eps[o["epreuve"]]["banque"], eps[o["epreuve"]]["annee"]), "%s — %s" % (eps[o["epreuve"]]["epreuve"], o["libelle"])) for o in self.p.table("documents") if o["epreuve"] in eps}
        pris = sorted(((u, x) for u, x in pris if u in ou), key=lambda y: ou[y[0]])
        if pris:
            li, avant = "", None
            for u, x in pris:
                if ou[u][0] != avant:
                    avant = ou[u][0]
                    li += '<tr><th colspan="3">%s</th></tr>' % e(avant)
                li += '<tr><td><a href="%s" target="_blank" rel="noopener">%s</a> <span class="x">%s</span></td><td><label style="margin:0;font-weight:400"><input type="checkbox" name="revoir" value="%s"> à revoir</label></td><td><label style="margin:0;font-weight:400"><input type="checkbox" name="oter" value="%s"> retirer</label></td></tr>' % (
                    e(u), e(court(ou[u][1] if genre != "cours" else x["titre"], 90)), e(src.get(x["source"], "")), e(u), e(u))
            out += "@@PEU@@<details><summary>Rangés d'office (%d)</summary>%s</details>" % (len(pris), section("", form("<table><tbody>%s</tbody></table>" % li, "Appliquer", "corriger", '<button class="s2" name="action" value="annuler">Annuler tout le tri automatique</button>')))
        if peu:
            out = out.replace("@@PEU@@", "") + "<details open><summary>Peu sûrs, laissés hors du site (%d)</summary>%s</details>" % (len(peu), section("", "<p class=\"x\">L'outil a une idée du chapitre, mais ni le titre ni la rubrique ne la confirment. Cocher ceux qui conviennent ; les autres restent hors du site. Rien n'oblige à les lire.</p>" + form("<table><tbody>%s</tbody></table>" % "".join(
                '<tr><td><input type="checkbox" name="placer" value="%s" aria-label="placer"></td><td><a href="%s" target="_blank" rel="noopener">%s</a> <span class="x">%s</span></td><td>%s</td></tr>' % (
                    e(u), e(u), e(court(x["titre"], 80)), e(" — ".join(y for y in (src.get(x["source"], ""), x.get("raison", "")) if y)), choix("ou:" + u, [(c, lib[c]) for c in dict.fromkeys(x["cibles"] + [n[0] for n in x.get("notes", [])]) if c in lib], x["cibles"][0])) for u, x in peu), "Placer les documents cochés", "placer")))
        out = out.replace("@@PEU@@", "")
        if ote:
            rang = sorted(ote, key=lambda y: -(y[1]["notes"][0][1] if y[1].get("notes") else 0))[:150]
            out += "<details><summary>Écartés (%d)</summary>%s</details>" % (len(ote), section("", form("<table><tbody>%s</tbody></table>" % "".join('<tr><td><a href="%s" target="_blank" rel="noopener">%s</a> <span class="x">%s</span></td><td><label style="margin:0;font-weight:400"><input type="checkbox" name="reprendre" value="%s"> reprendre</label></td></tr>' % (
                e(u), e(court(x["titre"], 90)), e(" — ".join(y for y in (src.get(x["source"], ""), x.get("raison", "")) if y)), e(u)) for u, x in rang), "Reprendre les documents cochés", "corriger")))
        return out, False

    def actions_tri(self, q, ecran):
        """Les boutons du bandeau. → réponse, ou None si l'action n'en est pas une"""
        if q["action"] == "auto":
            cle = (self.p.nom, "tri")
            if not TRAVAUX.get(cle) or TRAVAUX[cle].fini:
                TRAVAUX[cle] = tri.Tri(self.p).lancer()
            return ecran, ""
        if q["action"] == "annuler":
            return ecran, "Tri automatique annulé : %d document(s) de nouveau en attente." % tri.annuler(self.p)
        if q["action"] == "placer":
            C, ids, lignes, fait = self.p.candidats(), self.libelles(), [], {}
            L = [u for u in q.multi("placer") if u in C and q.get("ou:" + u) in ids]
            with cf.ThreadPoolExecutor(max_workers=6) as ex:
                verd = dict(zip(L, ex.map(lambda u: {"verdict": "ok", "code": 200} if C[u].get("ouvert") else mod_liens.juger(u), L)))
            types = tri.assurer_types(self.p, {C[u].get("genre_doc") or "cours" for u in L})
            for u in L:
                bon = verd[u]["verdict"] in ("ok", "refuse")
                fait[u] = {"etat": "pris" if bon else "rejet", "avis": "" if bon else "ecarte", "auto": False}
                if bon:
                    lignes.append({"cible": q["ou:" + u], "type": types[C[u].get("genre_doc") or "cours"], "libelle": tri.libelle(C[u]["titre"]), "url": u, "source": C[u]["source"]})
            n, _ = self.p.ajouter("ressources", lignes)
            self.p.changer_candidats(fait)
            self.noter_liens(verd)
            return ecran, "%d document(s) placé(s)%s." % (n, " ; %d lien(s) ne s'ouvrent pas, écartés" % (len(L) - len(lignes)) if len(L) > len(lignes) else "")
        if q["action"] == "corriger":
            oter, revoir, rep = set(q.multi("oter")), set(q.multi("revoir")) - set(q.multi("oter")), q.multi("reprendre")
            tri.retirer(self.p, oter, "rejet")
            tri.retirer(self.p, revoir, "")
            C = self.p.candidats()
            self.p.changer_candidats({u: {"etat": "", "avis": "doute", "auto": False} for u in rep if u in C})
            return ecran, "%d retiré(s), %d à revoir, %d repris." % (len(oter), len(revoir), len(rep))
        return None

    def get_cours(self, q):
        bandeau, enc = self.bandeau_tri("cours")
        if enc:
            return bandeau
        L = self.attente("cours")
        if any(x.get("avis") for _, x in L):      # le tri est passé : seules restent les questions
            L = [y for y in L if y[1].get("avis")]
        elif L and not q.get("main"):
            return bandeau + '<p class="x"><a href="?main=1">Trier à la main</a></p>'
        if not L:
            return section("", "<p>Aucune question. %s</p>" % ('<a href="recherche">Lancer une recherche</a>, ou passer à la suite.' if not bandeau else "Tout est rangé.")) + bandeau
        T, lib = tri.Trieur(self.p), self.libelles()
        cl, src = T.cl, {o["id"]: o["nom"] for o in self.p.table("sources")}
        types, out, tous = self.site["types_ressources"], "", self.tous_chapitres()
        for u, x in L:      # l'outil apprend à chaque réponse
            x["notes"] = T.notes(x)[:4]
        L.sort(key=lambda y: -(y[1]["notes"][0][1] if y[1]["notes"] else 0))
        ids = {t["id"] for t in types}
        for i, (u, x) in enumerate(L[:self.PAR_ECRAN]):
            props = list(dict.fromkeys(c for c in (x.get("cibles") or [cl.notion(c, x["titre"], x["texte"]) for c, _ in x["notes"]]) if c in lib)) or [cl.notion(c, x["titre"], x["texte"]) for c, _ in x["notes"]]
            typ = tri.type_de(u, x["titre"], x.get("texte", ""), hote(u) + " " + src.get(x["source"], ""), T.genre.get(x["source"], "cours"))
            typ = next((t["id"] for t in types if re.search(tri.EQUIVALENTS[typ], sans_accents(t["id"] + " " + t["nom"]))), x.get("type") if x.get("type") in ids else types[0]["id"])
            out += ('<div class="c"><input type="hidden" name="u%d" value="%s"><h3><a href="%s" target="_blank" rel="noopener">%s</a></h3><p class="x">%s%s — %s</p><div class="o">%s%s%s%s</div>'
                    '<details><summary>Autre chapitre, libellé, type</summary><div class="l"><div><label>Autre chapitre ou notion</label>%s</div><div><label>Libellé du lien</label>%s</div><div><label>Type</label>%s</div></div></details></div>') % (
                i, e(u), e(u), e(court(x["titre"], 110)), e(src.get(x["source"], x["source"])), ", PDF %d p." % x["pages"] if x.get("pages") else "", e(court(x["texte"], 220)),
                "".join(radio("c%d" % i, c, e(lib.get(c, c)), k == 0 and bool(x.get("avis"))) for k, c in enumerate(props)), radio("c%d" % i, "autre", "autre (à choisir dessous)", ident="a%d" % i), radio("c%d" % i, "rejet", "écarter"), radio("c%d" % i, "", "plus tard", not (x.get("avis") and props)),
                choix("k%d" % i, tous, "", "—", ' data-coche="a%d"' % i), texte("l%d" % i, tri.libelle(x["titre"])), choix("t%d" % i, [(t["id"], t["nom"]) for t in types], typ))
        return section("%d question(s)" % len(L), "<p class=\"x\">Les documents que l'outil n'a pas su ranger seul. La case la plus probable est cochée : corriger si besoin, puis enregistrer.</p>" + form(
            out, "Enregistrer et voir la suite", "tri", '<button class="s2" name="action" value="reste">Écarter les %d qui restent</button>' % len(L))) + bandeau

    def post_cours(self, q):
        r = self.actions_tri(q, "cours")
        if r:
            return r
        cand = self.p.candidats()
        if q["action"] == "reste":
            L = self.attente("cours")
            self.p.changer_candidats({u: {"etat": "rejet"} for u, _ in L})
            return "cours", "%d document(s) rejeté(s)." % len(L)
        fait = {}
        valides, n_rej, ids = [], 0, self.libelles()
        for i in range(self.PAR_ECRAN):
            u, c = q.get("u%d" % i, ""), q.get("c%d" % i, "")
            if u not in cand or not c:
                continue
            if c == "autre" and q.get("k%d" % i):
                c = q["k%d" % i]
            if c == "rejet":
                fait[u] = {"etat": "rejet"}
                n_rej += 1
            elif c in ids:
                valides.append((u, c, q.get("l%d" % i, "").strip() or court(cand[u]["titre"], 60), q.get("t%d" % i, "")))
        mal = []
        with cf.ThreadPoolExecutor(max_workers=3) as ex:
            verd = dict(ex.map(lambda v: (v[0], mod_liens.juger(v[0])), valides))
        bons = []
        for u, c, l, t in valides:
            if verd[u]["verdict"] in ("ok", "refuse"):
                bons.append({"cible": c, "type": t, "libelle": l, "url": u, "source": cand[u]["source"]})
                fait[u] = {"etat": "pris"}
            else:
                fait[u] = {"etat": "rejet"}
                mal.append("%s (%s)" % (court(l, 40), verd[u]["verdict"]))
        n, _ = self.p.ajouter("ressources", bons)
        self.p.changer_candidats(fait)
        self.noter_liens(verd)
        return "cours", "%d lien(s) ajouté(s), %d rejeté(s).%s" % (n, n_rej, " Le lien ne s'ouvre pas, écarté : " + " ; ".join(mal) if mal else "")

    def noter_liens(self, verd):
        tri.noter_liens(self.p, verd)

    # ═════ 6. Trier les annales ═════
    def champs_annale(self, i, u, x):
        s = self.site
        c = x.get("champs") or tri.Trieur(self.p).annale(u, x, [o["epreuve"] for o in self.p.table("epreuves")])
        ban, dom, oral = c["b"], c["d"], c["v"] == "oraux"
        return ('<div class="l"><div><label>Concours</label>%s</div><div><label>Année</label>%s</div><div><label>Épreuve</label>%s</div><div><label>Matière</label>%s</div><div><label>Document</label>%s</div><div><label>Vue</label>%s</div></div>'
                '<label>Sujet <span class="x">— l\'intitulé, s\'il tient en une ligne</span></label>%s') % (
            choix("b%d" % i, [(b["id"], b["nom"]) for b in s["banques"]], ban, "—"), texte("y%d" % i, c["y"], "2026"), texte("n%d" % i, c["n"], "Droit civil", extra=' list="eps"'),
            choix("d%d" % i, [(d["id"], d.get("court") or d["nom"]) for d in s["domaines"]] + [("*", "toutes")], dom, "—"),
            choix("g%d" % i, [(k, NOMS_NATURES[k]) for k in NATURES], c["g"]), choix("v%d" % i, [("ecrits", "Écrits"), ("oraux", "Oraux")], "oraux" if oral else "ecrits"), texte("s%d" % i, ""))

    def get_annales(self, q):
        bandeau, enc = self.bandeau_tri("annale")
        if enc:
            return bandeau
        L = sorted(self.attente("annale"), key=lambda y: (y[1].get("annee") or "0", y[1]["source"]), reverse=True)
        noms = "".join('<option value="%s">' % e(x) for x in sorted({o["epreuve"] for o in self.p.table("epreuves")}))
        out = '<datalist id="eps">%s</datalist>' % noms
        src = {o["id"]: o["nom"] for o in self.p.table("sources")}
        if not self.site["banques"]:
            return section("", '<p>Aucun concours dans le <a href="plan">plan</a> : rien à trier ici.</p>')
        if any(x.get("avis") for _, x in L):
            L = [y for y in L if y[1].get("avis")]
        elif not q.get("main") and L:
            L = []
        if L:
            c = ""
            for i, (u, x) in enumerate(L[:self.PAR_ECRAN]):
                c += '<div class="c"><input type="hidden" name="u%d" value="%s"><h3><a href="%s" target="_blank" rel="noopener">%s</a></h3><p class="x">%s — %s</p><div class="o">%s%s%s%s</div>%s</div>' % (
                    i, e(u), e(u), e(court(x.get("lien") or x["titre"], 110)), e(src.get(x["source"], "")), e(x.get("raison") or court(x["texte"], 220) or x["titre"]),
                    radio("c%d" % i, "oui", "annale : l'enregistrer"), radio("c%d" % i, "cours", "c'est un cours"), radio("c%d" % i, "rejet", "rejeter"), radio("c%d" % i, "", "plus tard", True), self.champs_annale(i, u, x))
            c = '<p><button type="button" class="s2" style="margin:0" onclick="this.form.querySelectorAll(\'input[value=oui]\').forEach(function(x){x.checked=true})">Tout cocher « annale »</button></p>' + c
            out += section("%d question(s)" % len(L), form(c, "Enregistrer et voir la suite", "tri", '<button class="s2" name="action" value="reste">Rejeter les %d qui restent</button>' % len(L)))
        out += bandeau
        out += section("Ajouter une annale à la main", form('<label>Adresse du document</label>%s%s' % (texte("u0", "", "https://….pdf", "url"), '<input type="hidden" name="c0" value="oui">' + self.champs_annale(0, "", {"titre": ""})), "Ajouter", "main"))
        eps = self.p.table("epreuves")
        if eps:
            docs = {}
            for o in self.p.table("documents"):
                docs.setdefault(o["epreuve"], []).append(o)
            out += "<details><summary>Épreuves enregistrées (%d)</summary><table><tbody>%s</tbody></table></details>" % (len(eps), "".join("<tr><td>%s</td><td>%s</td><td>%s</td></tr>" % (
                e(o["annee"]), e("%s · %s" % (o["banque"], o["epreuve"])), " · ".join('<a href="%s" target="_blank" rel="noopener">%s</a>' % (e(d["url"]), e(d["libelle"] or NOMS_NATURES.get(d["nature"], ""))) for d in docs.get(o["id"], []))) for o in sorted(eps, key=lambda o: o["annee"], reverse=True)))
        return out

    def post_annales(self, q):
        r = self.actions_tri(q, "annales")
        if r:
            return r
        cand = self.p.candidats()
        if q["action"] == "reste":
            self.p.changer_candidats({u: {"etat": "rejet"} for u, _ in self.attente("annale")})
            return "annales", "Documents rejetés."
        bq, dom = {b["id"]: b["nom"] for b in self.site["banques"]}, {d["id"] for d in self.site["domaines"]} | {"*"}
        n, mal, verd, fait = 0, [], {}, {}
        for i in range(self.PAR_ECRAN):
            u, c = q.get("u%d" % i, "").strip(), q.get("c%d" % i, "")
            if not u or not c:
                continue
            if c in ("rejet", "cours"):
                if u in cand:
                    fait[u] = {"etat": "rejet"} if c == "rejet" else {"genre": "cours"}
                continue
            b, y, nom, d, g, v = (q.get(k + str(i), "").strip() for k in "byndgv")
            titre = court(cand.get(u, {}).get("titre") or u.rsplit("/", 1)[-1], 40)
            pb = url_interdite(u) or ("choisir le concours" if b not in bq else "") or ("écrire l'année" if not re.fullmatch(r"(19|20)\d\d", y) else "") or ("écrire le nom de l'épreuve" if not nom else "") or ("choisir la matière" if d not in dom else "")
            if pb:
                mal.append("%s : %s" % (titre, pb))
                continue
            r = verd[u] = mod_liens.juger(u)
            if r["verdict"] not in ("ok", "refuse"):
                mal.append("%s : le lien ne s'ouvre pas (%s)" % (titre, r["verdict"]))
                if u in cand:
                    fait[u] = {"etat": "rejet"}
                continue
            idt = slug("%s-%s-%s%s" % (b, y, "oral-" if v == "oraux" else "", nom))
            s = next((o["id"] for o in self.p.table("sources") if hote(u) in o["hotes"].split()), "")
            self.p.ajouter("epreuves", [{"id": idt, "annee": y, "banque": b, "epreuve": nom, "filieres": self.site.get("filiere_annales") or "*", "domaines": d, "vue": v if v in ("ecrits", "oraux") else "ecrits", "sujet": q.get("s%d" % i, "").strip()}])
            n += self.p.ajouter("documents", [{"epreuve": idt, "nature": g if g in NATURES else "autre", "libelle": NOMS_NATURES.get(g, "Document").split(",")[0], "url": u, "source": s}])[0]
            if u in cand:
                fait[u] = {"etat": "pris"}
        self.p.changer_candidats(fait)
        self.noter_liens(verd)
        if mal and not n:
            raise Erreur(" ; ".join(mal))
        return "annales", "%d document(s) enregistré(s).%s" % (n, " À compléter : " + " ; ".join(mal) if mal else "")

    # ═════ 7. Liens ═════
    def get_liens(self, q):
        t = TRAVAUX.get((self.p.nom, "liens"))
        if t and not t["fini"]:
            return section("Contrôle en cours — %d s" % (time.time() - t["debut"]), "<p>Chaque lien est ouvert, un par un, sans brusquer les sites. Compter une à deux minutes pour 300 liens.</p>")
        etat, ad = self.p.liens(), mod_liens.adresses(self.p)
        compte = {}
        for u in ad:
            v = etat.get(u, {}).get("verdict", "à contrôler")
            compte[v] = compte.get(v, 0) + 1
        noms = {"ok": "s'ouvrent", "casse": "cassés", "refuse": "refusent les robots : à ouvrir soi-même", "panne": "sans réponse : à revoir demain", "telechargement": "à téléchargement forcé", "connexion": "derrière une connexion", "http": "en http", "page": "donnent une page au lieu du PDF"}
        out = section("%d lien(s)" % len(ad), "<p>%s</p>" % " · ".join("<b>%d</b> %s" % (n, e(noms.get(k, k))) for k, n in sorted(compte.items())) + form("", "Contrôler tous les liens", "controle", '<button class="s2" name="action" value="courriels">Préparer les modèles de courriel</button>'))
        ennuis = [(u, etat[u], ou) for u, ou in ad.items() if etat.get(u) and etat[u]["verdict"] != "ok"]
        if ennuis:
            out += section("À revoir (%d)" % len(ennuis), form("".join('<div class="c"><input type="hidden" name="u%d" value="%s"><h3><a href="%s" target="_blank" rel="noopener">%s</a></h3><p class="x">%s — %s</p><div class="o">%s%s</div>%s</div>' % (
                i, e(u), e(u), e(court(u, 90)), e(noms.get(x["verdict"], x["verdict"])), e(", ".join(ou[:3])), radio("c%d" % i, "", "garder", True), radio("c%d" % i, "retirer", "retirer"), texte("r%d" % i, "", "ou nouvelle adresse : https://…", "url")) for i, (u, x, ou) in enumerate(ennuis[:40])), "Enregistrer", "corriger"))
        return out

    def post_liens(self, q):
        cle = (self.p.nom, "liens")
        if q["action"] == "courriels":
            n, d = suivi.courriels(self.p)
            return "liens", "%d modèles écrits dans %s. Aucun n'est envoyé." % (n, d)
        if q["action"] == "controle":
            if not TRAVAUX.get(cle) or TRAVAUX[cle]["fini"]:
                t = TRAVAUX[cle] = {"fini": False, "debut": time.time()}

                def go():
                    try:
                        mod_liens.controler(self.p, tout=True, muet=True)
                    finally:
                        t["fini"] = True
                threading.Thread(target=go, daemon=True).start()
            return "liens", ""
        n, verd = 0, {}
        tables = {t: self.p.table(t) for t in ("ressources", "documents")}
        for i in range(40):
            u, nv = q.get("u%d" % i, ""), q.get("r%d" % i, "").strip()
            if not u or not (nv or q.get("c%d" % i)):
                continue
            if nv:
                if url_interdite(nv):
                    raise Erreur("%s : %s" % (nv, url_interdite(nv)))
                verd[nv] = mod_liens.juger(nv)
                if verd[nv]["verdict"] not in ("ok", "refuse"):
                    raise Erreur("La nouvelle adresse ne s'ouvre pas : %s" % nv)
            for L in tables.values():
                for o in L:
                    if o["url"].split("#")[0] == u:
                        if nv:
                            o["url"] = nv
                        else:
                            o["etat"] = "retire"
                        n += 1
        for t, L in tables.items():
            self.p.ecrire_table(t, L)
        self.noter_liens(verd)
        return "liens", "%d lien(s) corrigé(s)." % n

    # ═════ 8. Vue par notion ═════
    def get_notions(self, q):
        auto = set() if q.get("tout") else set(self.p.etat().get("sans_notion_auto", []))
        conc = {o["epreuve"] for o in self.p.table("concordances")}
        faits = conc | set(self.p.etat().get("sans_notion", [])) | auto
        L = [o for o in self.p.table("epreuves") if o["vue"] == "ecrits" and o["id"] not in faits]
        if not L:
            return section("", "<p>Aucune question : %d épreuve(s) rattachée(s) à un chapitre.%s</p>" % (len(conc), ' Les %d autres restent dans la liste par année ; <a href="?tout=1">les rattacher à la main</a>.' % len(auto - conc) if auto - conc else "") if faits else '<p>Aucune épreuve pour l\'instant : voir <a href="annales">Annales à trier</a>.</p>')
        cl, lib, docs = Classeur(self.p), self.libelles(), {}
        for o in self.p.table("documents"):
            docs.setdefault(o["epreuve"], []).append(o)
        out = ""
        for i, o in enumerate(sorted(L, key=lambda o: o["annee"], reverse=True)[:5]):
            texte_, dom = "", None if "*" in o["domaines"] else o["domaines"].split()
            for d in docs.get(o["id"], []):
                if d["nature"] in ("enonce", "rapport", "corrige"):
                    try:
                        f, t = telecharger(d["url"])
                        texte_ += " ".join(pages_pdf(f)[:3] if t == "pdf" else [page_html(f, d["url"])[0]])[:4000]
                    except Exception:
                        pass
                    if d["nature"] == "enonce" and len(texte_) > 600:
                        break
            notes = cl.noter(o["sujet"], " ".join(texte_.split()), dom)[:5]
            props = [c for c, _ in notes]
            net = notes[0][0] if notes and (len(notes) < 2 or notes[0][1] >= 1.5 * notes[1][1]) else ""
            chaps = [x for x in self.tous_chapitres(False) if x[0] in cl.domaine and (not dom or cl.domaine[x[0]] in dom)]
            out += '<div class="c"><input type="hidden" name="e%d" value="%s"><h3>%s</h3><p class="x">%s</p><label>Sujet</label>%s<div class="o">%s<label><input type="checkbox" name="c%d" value="*"> aucun chapitre</label></div><div class="l"><div><label>Autre chapitre</label>%s</div><div><label>Ce que le sujet demande <span class="x">(3 à 6 mots)</span></label>%s</div></div></div>' % (
                i, e(o["id"]), e("%s %s — %s" % (o["banque"], o["annee"], o["epreuve"])), " · ".join('<a href="%s" target="_blank" rel="noopener">%s</a>' % (e(d["url"]), e(d["libelle"] or d["nature"])) for d in docs.get(o["id"], [])), texte("s%d" % i, o["sujet"]),
                "".join('<label><input type="checkbox" name="c%d" value="%s"%s> %s</label>' % (i, e(c), " checked" if c == net else "", e(lib.get(c, c))) for c in props), i, choix("k%d" % i, chaps, "", "—"), texte("t%d" % i, ""))
        return section("%d épreuve(s) à rattacher" % len(L), "<p class=\"x\">Cocher un à trois chapitres : ceux sans lesquels le sujet ne se traite pas. Sans coche, l'épreuve reste dans la liste.</p>" + form(out, "Enregistrer et voir la suite", "conc"))

    def post_notions(self, q):
        eps, et, n, ids = self.p.table("epreuves"), self.p.etat(), 0, self.libelles()
        par = {o["id"]: o for o in eps}
        for i in range(5):
            x = par.get(q.get("e%d" % i, ""))
            if not x:
                continue
            x["sujet"] = q.get("s%d" % i, "").strip()
            C = [c for c in q.multi("c%d" % i) + [q.get("k%d" % i, "")] if c]
            if "*" in C:
                et.setdefault("sans_notion", []).append(x["id"])
            th = q.get("t%d" % i, "").strip() or court(x["sujet"], 45)
            n += self.p.ajouter("concordances", [{"chapitre": c, "epreuve": x["id"], "theme": th} for c in dict.fromkeys(C) if c in ids])[0]
        self.p.ecrire_table("epreuves", eps)
        self.p.ecrire_etat(et)
        return "notions", "%d rattachement(s) enregistré(s)." % n

    # ═════ 9. Analyses ═════
    def get_analyses(self, q):
        eps, docs, out = self.p.table("epreuves"), self.p.table("documents"), ""
        fa = self.site.get("filiere_annales") or self.site["filieres"][-1]["id"]
        for d in self.site["domaines"]:
            for v, nv in (("ecrits", "écrits"), ("oraux", "oraux")):
                L = [o for o in eps if o["vue"] == v and (d["id"] in o["domaines"].split() or "*" in o["domaines"])]
                if not L:
                    continue
                k = "%s--%s--%s" % (fa, d["id"], v)
                a = lire_json(self.p.donnees / "analyses" / (k + ".json"), {})
                ids = {o["id"]: o for o in L}
                rap = [x for x in docs if x["epreuve"] in ids and x["nature"] in ("rapport", "corrige")]
                out += section("%s · %s <span class=\"x\">%d épreuves</span>" % (e(d["nom"]), nv, len(L)), '<p class="x">Rapports à lire : %s</p>' % (" · ".join('<a href="%s" target="_blank" rel="noopener">%s %s</a>' % (e(x["url"]), e(ids[x["epreuve"]]["banque"]), e(ids[x["epreuve"]]["annee"])) for x in rap[:14]) or "aucun") + form(
                    '<input type="hidden" name="cle" value="%s"><label>Présentation <span class="x">— deux ou trois lignes</span></label>%s<label>Conseils <span class="x">— un par ligne : titre : phrase</span></label>%s<label>Erreurs relevées par les jurys <span class="x">— une par ligne</span></label>%s<label>Par concours <span class="x">— un par ligne : nom : phrase</span></label>%s' % (
                        k, zone("texte", a.get("texte", "")), zone("conseils", "\n".join("%s : %s" % (x["titre"], x["texte"]) for x in a.get("conseils", [])), "Définir les termes : le jury attend une définition de chaque mot du sujet."),
                        zone("erreurs", "\n".join(a.get("erreurs", []))), zone("banques", "\n".join("%s : %s" % x for x in a.get("banques", {}).items()))), "Enregistrer", "analyse"))
        return (("<p>Facultatif. La part de chaque chapitre et le tableau par concours sont <b>calculés par l'outil</b> dès qu'une présentation est écrite ; les conseils se tirent de la lecture des rapports, en ses propres mots.</p>" + out) if out else section("", "<p>Aucune épreuve pour l'instant.</p>"))

    def post_analyses(self, q):
        k = q["cle"]
        if not re.fullmatch(r"[\w-]+--[\w-]+--(ecrits|oraux)", k):
            raise Erreur("Analyse inconnue.")
        f = self.p.donnees / "analyses" / (k + ".json")
        ancien = {x["titre"]: x for x in lire_json(f, {}).get("conseils", [])}

        def deux(x):
            a, s, b = x.partition(" : ") if " : " in x else x.partition(":")
            return a.strip(), b.strip()
        bq = {b["nom"]: b["id"] for b in self.site["banques"]}
        o = {"texte": q.get("texte", "").strip(), "conseils": [], "erreurs": lignes(q.get("erreurs", "")), "banques": {}}
        for x in lignes(q.get("conseils", "")):
            t, p = deux(x)
            o["conseils"].append({"titre": t, "texte": p, "epreuves": ancien.get(t, {}).get("epreuves", [])})
        for x in lignes(q.get("banques", "")):
            t, p = deux(x)
            o["banques"][bq.get(t, t)] = p
        if not any(o.values()):
            f.unlink(missing_ok=True)
            return "analyses", "Analyse retirée."
        ecrire_json(f, o)
        return "analyses", "Analyse enregistrée."

    # ═════ 10. Informations ═════
    MODELE = "titre: Les concours\ndesc: dates et épreuves des concours préparés\nmenu: Concours\nordre: 2\n\n## Calendrier\n\n{{calendrier}}\n\n## Épreuves\n\n- **Concours** : épreuves, durées, coefficients. [Site officiel](https://…).\n"

    def get_informations(self, q):
        cal = "\n".join(" | ".join(o[k] for k in ("banque", "evenement", "debut", "fin", "url")) for o in self.p.table("calendrier"))
        f = self.p.donnees / "infos" / "concours.md"
        men = self.p.donnees / "infos" / "mentions-legales.md"
        etu = self.p.donnees / "infos" / "etudes.md"
        auto = section("Page « Études et débouchés »", "<p>Écrite d'office d'après l'état des lieux : effectifs, masters, universités, concours.</p>" + form('<details><summary>La corriger</summary>%s</details>' % zone("etu", lire_texte(etu), haut=True), "Enregistrer la page", "etu", '<button class="s2" name="action" value="sansetu">Ne pas mettre cette page</button>')) if etu.exists() else ""
        return auto + section("Calendrier des concours", "<p>Dates officielles seulement ; une date non publiée ne s'écrit pas.</p>" + form('<label>Une ligne par date <span class="x">— concours | évènement | début | fin | page officielle (dates : 2027-04-21)</span></label>%s' % zone("cal", cal, "BCE | Écrits | 2027-04-21 | 2027-04-28 | https://…"), "Enregistrer le calendrier", "cal")) + section(
            "Page « Les concours »", form(zone("md", lire_texte(f) if f.exists() else self.MODELE, haut=True), "Enregistrer la page", "md", '<button class="s2" name="action" value="sans">Ne pas mettre cette page</button>')) + section(
            "Mentions légales", "<p>Obligatoires en France pour un site en ligne.</p>" + form('<div class="l"><div><label>Éditeur du site</label>%s</div><div><label>Contact</label>%s</div><div><label>Hébergeur</label>%s</div></div>' % (texte("editeur"), texte("contact"), texte("hebergeur")), "Enregistrer les mentions", "mentions") + ("<p class=\"x\">Page déjà écrite.</p>" if men.exists() else ""))

    def post_informations(self, q):
        d = self.p.donnees / "infos"
        if q["action"] == "cal":
            bq, L, mal = {b["nom"].lower(): b["id"] for b in self.site["banques"]}, [], []
            bq.update({b["id"].lower(): b["id"] for b in self.site["banques"]})
            for x in lignes(q.get("cal", "")):
                c = (cases(x) + [""] * 5)[:5]
                ok = c[0].lower() in bq and all(not y or re.fullmatch(r"\d{4}-\d\d-\d\d", y) for y in c[2:4]) and c[2] and (not c[4] or not url_interdite(c[4]))
                (L.append({"banque": bq[c[0].lower()], "evenement": c[1], "debut": c[2], "fin": c[3], "url": c[4]}) if ok else mal.append(x))
            if mal:
                raise Erreur("Ligne(s) à corriger (concours du plan, dates AAAA-MM-JJ, adresse en https) : " + " ; ".join(mal))
            self.p.ecrire_table("calendrier", L)
            return "informations", "%d date(s) enregistrée(s)." % len(L)
        if q["action"] == "etu":      # corrigée à la main : l'outil ne la réécrira plus
            ecrire(d / "etudes.md", q.get("etu", "").replace("\r", "").replace("outil: oui\n", "").strip() + "\n")
            return "informations", "Page enregistrée."
        if q["action"] == "sansetu":
            (d / "etudes.md").unlink(missing_ok=True)
            return "informations", "Page retirée."
        if q["action"] == "sans":
            (d / "concours.md").unlink(missing_ok=True)
            return "informations", "Page retirée."
        if q["action"] == "mentions":
            if not q.get("editeur", "").strip():
                raise Erreur("Indiquer l'éditeur du site.")
            ecrire(d / "mentions-legales.md", "titre: Mentions légales\ndesc: éditeur, hébergeur, contact\nmenu:\nordre: 9\n\n- **Éditeur** : %s\n- **Contact** : %s\n- **Hébergeur** : %s\n\nCe site n'héberge aucun des documents recensés : il renvoie par des liens vers les sites qui les publient.\n" % tuple(q.get(k, "").strip() for k in ("editeur", "contact", "hebergeur")))
            return "informations", "Mentions légales enregistrées."
        t = q.get("md", "").replace("\r", "")
        if "https://…" in t:
            raise Erreur("Remplacer « https://… » par la vraie adresse, ou l'enlever.")
        ecrire(d / "concours.md", t.strip() + "\n")
        return "informations", "Page enregistrée."

    # ═════ 11. Outils ═════
    TYPES_OUTILS = {"frise": ("Chronologie", "date | titre | explication | thème", "1919 | Traité de Versailles | Création de la Société des Nations | Guerres et paix"),
                    "cartes": ("Cartes à retourner", "recto | verso | thème", "Adam Smith, 1776 | La Richesse des nations : division du travail | Économie"),
                    "association": ("Associer deux à deux", "élément | son pendant", "OTAN | 1949"),
                    "methode": ("Méthode guidée", "étape | durée | consigne | aide ; un sujet à tirer au sort commence par « ? »", "? La responsabilité sans faute\nTermes du sujet | 20 min | Définir chaque mot | Distinguer les sens")}

    def outils(self):
        return [(f.stem, lire_json(f)) for f in sorted((self.p.donnees / "labos").glob("*.json"))]

    @staticmethod
    def contenu(x):
        t = x.get("type")
        if t == "frise":
            return "\n".join(" | ".join([y["date"], y["titre"], y.get("texte", ""), y.get("theme", "")]).rstrip(" |") for y in x["evenements"])
        if t == "cartes":
            return "\n".join(" | ".join([y["recto"], y["verso"], y.get("theme", "")]).rstrip(" |") for y in x["cartes"])
        if t == "association":
            return "\n".join(" | ".join(y) for y in x["paires"])
        if t == "methode":
            return "\n".join(["? " + (y if isinstance(y, str) else y["texte"]) for y in x.get("sujets", [])] + [" | ".join([y["titre"], y.get("duree", ""), y.get("consigne", ""), y.get("aide", "")]).rstrip(" |") for y in x["etapes"]])
        return None

    def get_outils(self, q):
        ed, L = q.get("id", ""), self.outils()
        x = dict(L).get(ed)
        typ = (x or {}).get("type") or q.get("type") or "frise"
        typ = typ if typ in self.TYPES_OUTILS else "frise"
        nom, forme, ex = self.TYPES_OUTILS[typ]
        tab = "".join("<tr><td><b>%s</b><br><span class=\"x\">%s</span></td><td>%s</td></tr>" % (e(o["titre"]), e(o.get("description", "")), '<a href="outils?id=%s">modifier</a>' % e(i) if self.contenu(o) is not None else '<span class="x">modèle fourni</span>') for i, o in L)
        out = section("Outils du site (%d)" % len(L), "<table><tbody>%s</tbody></table>" % tab) if L else ""
        out += section("Modifier « %s »" % e(x["titre"]) if x else "Ajouter un outil", ("" if x else '<div class="o">%s</div>' % "".join('<a class="bt %s" href="outils?type=%s">%s</a>' % ("" if k == typ else "s2", k, e(v[0])) for k, v in self.TYPES_OUTILS.items())) + form(
            '<input type="hidden" name="id" value="%s"><input type="hidden" name="type" value="%s"><div class="l"><div><label>Titre</label>%s</div><div><label>Rubrique</label>%s</div><div><label>Description courte</label>%s</div></div><label>Contenu <span class="x">— une ligne par élément : %s</span></label>%s' % (
                e(ed if x else ""), typ, texte("titre", x["titre"] if x else ""), texte("groupe", x.get("groupe", "") if x else "", "Outils"), texte("description", x.get("description", "") if x else ""), e(forme), zone("contenu", self.contenu(x) if x else "", ex, True)),
            "Enregistrer l'outil", "outil", '<button class="s2" name="action" value="retirer">Retirer cet outil</button>' if x else ""))
        return out

    def post_outils(self, q):
        d = self.p.donnees / "labos"
        ident = slug(q.get("id") or q.get("titre", ""), 40)
        if q["action"] == "retirer":
            (d / (ident + ".json")).unlink(missing_ok=True)
            return "outils", "Outil retiré."
        titre, typ, L = q.get("titre", "").strip(), q.get("type", ""), lignes(q.get("contenu", ""))
        if not titre or typ not in self.TYPES_OUTILS or not L:
            raise Erreur("Un outil a besoin d'un titre et d'au moins une ligne.")
        x = dict(lire_json(d / (ident + ".json"), {}), titre=titre, type=typ, groupe=q.get("groupe", "").strip() or "Outils", description=q.get("description", "").strip())
        C = [(cases(y) + ["", "", ""])[:4] for y in L]

        def net(o):
            return {k: v for k, v in o.items() if v}
        if typ in ("cartes", "association") and any(not c[1] for c in C):
            raise Erreur("Il manque un « | » à la ligne : " + next(y for y, c in zip(L, C) if not c[1]))
        if typ == "frise":
            x["evenements"] = [net({"date": c[0], "titre": c[1] or c[0], "texte": c[2], "theme": c[3]}) for c in C]
        elif typ == "cartes":
            x["cartes"] = [net({"recto": c[0], "verso": c[1], "theme": c[2]}) for c in C]
        elif typ == "association":
            x["paires"] = [c[:2] for c in C]
        else:
            avant = {y["texte"]: y for y in x.get("sujets", []) if isinstance(y, dict)}
            x["sujets"] = [avant.get(y[1:].strip(), y[1:].strip()) for y in L if y.startswith("?")]
            x["etapes"] = [net({"titre": c[0], "duree": c[1], "consigne": c[2], "aide": c[3]}) for y, c in zip(L, C) if not y.startswith("?")]
        ecrire_json(d / (ident + ".json"), x)
        return "outils", "Outil « %s » enregistré." % titre

    # ═════ 12. QCM ═════
    def sections_outils(self):
        for i, o in self.outils():
            for s in o.get("sections", [o]):
                yield i, o, s

    def get_qcm(self, q):
        d = self.p.donnees / "qcm"
        F = sorted(d.glob("*.txt")) if d.is_dir() else []
        ed = next((f for f in F if f.stem == q.get("id")), None)
        out = section("Lots de questions (%d)" % len(F), "<table><tbody>%s</tbody></table>" % "".join('<tr><td><b>%s</b></td><td>%d questions</td><td><a href="qcm?id=%s">modifier</a></td></tr>' % (e((re.search(r"(?m)^titre:\s*(.*)", t) or [0, f.stem])[1]), len(re.findall(r"(?m)^Q:", t)), e(f.stem)) for f in F for t in [lire_texte(f)])) if F else ""
        nb = sum(len(s.get("evenements", []) or s.get("cartes", []) or s.get("paires", [])) for _, _, s in self.sections_outils())
        doms = [(x["id"], x["nom"]) for x in self.site["domaines"]]
        if nb >= 6:
            out += section("Fabriquer un lot d'après les outils", "<p>L'outil tire dix questions simples des chronologies, cartes et associations (%d éléments) : dates, définitions, auteurs. À relire.</p>" % nb + form('<label>Matière</label>%s' % choix("dom", doms), "Fabriquer un lot", "fabriquer"))
        ex = "titre: Le contrat\ngroupe: Droit des obligations\n\nQ: Le dol suppose :\n+ une intention de tromper\n- une erreur sur le prix seulement\n- un écrit\n- la présence d'un tiers\nC: Article 1137 du Code civil : manœuvres, mensonges ou dissimulation intentionnelle.\n"
        out += section("Modifier ce lot" if ed else "Écrire un lot", form('<input type="hidden" name="id" value="%s">%s<label>Questions <span class="x">— « Q: » la question, « + » une bonne réponse, « - » une mauvaise, « C: » la correction</span></label>%s' % (
            e(ed.stem) if ed else "", "" if ed else "<label>Matière</label>" + choix("dom", doms), zone("txt", lire_texte(ed) if ed else q.get("txt", ""), ex, True)), "Enregistrer le lot", "lot", '<button class="s2" name="action" value="retirer">Retirer ce lot</button>' if ed else ""))
        return out

    def post_qcm(self, q):
        d = self.p.donnees / "qcm"
        dom = q.get("dom") or (q.get("id", "").split("--") + [""])[0]
        if q["action"] == "retirer":
            (d / (slug_fichier(q["id"]) + ".txt")).unlink(missing_ok=True)
            return "qcm", "Lot retiré."
        n = 1
        while (d / ("%s--%d.txt" % (dom, n))).exists():
            n += 1
        if q["action"] == "fabriquer":
            t = self.fabriquer(dom, n)
            f = d / ("%s--%d.txt" % (dom, n))
        else:
            t = q.get("txt", "").replace("\r", "").strip()
            f = d / ((slug_fichier(q["id"]) if q.get("id") else "%s--%d" % (dom, n)) + ".txt")
        ancien = lire_texte(f) if f.exists() else None
        ecrire(f, t + "\n")
        try:
            from .pages import Generateur
            Generateur(self.p).lire_qcm()
        except Erreur as x:
            f.unlink() if ancien is None else ecrire(f, ancien)
            raise Erreur("Lot non enregistré — %s" % x)
        return "qcm", "Lot enregistré."

    def fabriquer(self, dom, n):
        """Questions à une bonne réponse tirées des frises, cartes et associations ; les leurres sont d'autres éléments du même type."""
        import random
        r, Q = random.Random("%s%d" % (dom, n)), []

        def leurres(bon, tous, k=3):
            L = [x for x in dict.fromkeys(tous) if x != bon]
            return r.sample(L, min(k, len(L)))
        for _, o, s in self.sections_outils():
            if s.get("evenements"):
                dates = [x["date"] for x in s["evenements"]]
                for x in s["evenements"]:
                    an = re.search(r"\d{3,4}", x["date"])
                    pr = sorted((d for d in set(dates) if d != x["date"] and re.search(r"\d{3,4}", d)), key=lambda d: abs(int(re.search(r"\d{3,4}", d).group()) - int(an.group()))) if an else []
                    if len(pr) >= 3:
                        Q.append(("De quand date l'évènement suivant : %s ?" % x["titre"], x["date"], r.sample(pr[:6], 3), "%s : %s.%s" % (x["date"], x["titre"], " " + x["texte"] if x.get("texte") else "")))
            for x in s.get("cartes", []):
                m = [y["verso"] for y in s["cartes"] if y.get("theme") == x.get("theme")]
                if len(set(m)) >= 4:
                    Q.append(("À quoi correspond : %s ?" % x["recto"], x["verso"], leurres(x["verso"], m), "%s — %s" % (x["recto"], x["verso"])))
            for a, b in s.get("paires", []):
                m = [y[1] for y in s["paires"]]
                if len(set(m)) >= 4:
                    Q.append(("Associer : %s" % a, b, leurres(b, m), "%s : %s." % (a, b)))
        if len(Q) < 4:
            raise Erreur("Pas assez d'éléments dans les outils : il en faut au moins quatre de même nature.")
        r.shuffle(Q)
        net = lambda x: re.sub(r"[*_`]", "", x)
        return "titre: Repères\ngroupe: Repères\n\n" + "\n\n".join("Q: %s\n+ %s\n%s\nC: %s" % (net(a), net(b), "\n".join("- " + net(x) for x in l), net(c)) for a, b, l, c in Q[(n - 1) * 10 % max(1, len(Q) - 9):][:10]) + "\n"

    # ═════ 13. Export ═════
    def get_export(self, q):
        err, ale, ch = verifier(self.p)
        z = sorted((self.p.dossier / "export").glob("*.zip"))
        out = section("État du site", ("<p><b>%d point(s) à corriger</b></p><ul>%s</ul>" % (len(err), "".join("<li>%s</li>" % e(x) for x in err[:20])) if err else "<p>Aucune règle enfreinte.</p>") + (
            "<details><summary>%d remarque(s)</summary><ul>%s</ul></details>" % (len(ale), "".join("<li>%s</li>" % e(x) for x in ale[:40])) if ale else "") + "<table><tbody>%s</tbody></table>" % "".join("<tr><td>%s</td><td><b>%s</b></td></tr>" % (e(k), v) for k, v in ch.items()) + form("", "Construire le site et son archive", "export"))
        if z:
            out += section("Dernière archive", "<p><code>%s</code> (%.2f Mo)</p><p>À envoyer chez l'hébergeur : voir le mode d'emploi, « Mettre en ligne ».</p>" % (e(z[-1]), z[-1].stat().st_size / 1e6), "ok")
        out += section("Chaque semaine", "<p>Revenir à l'écran <a href=\"liens\">Liens</a>, « Contrôler tous les liens », puis refaire l'export. Une nouvelle <a href=\"recherche\">recherche</a> ne propose que les documents jamais vus.</p>")
        return out

    def post_export(self, q):
        from .controle import controler
        from .pages import Generateur
        err, _, _ = verifier(self.p)
        if err:
            raise Erreur("%d point(s) à corriger d'abord." % len(err))
        r = Generateur(self.p).tout()
        err, _, _ = controler(self.p)
        if err:
            raise Erreur("Site construit, mais %d erreur(s) : %s" % (len(err), " ; ".join(err[:5])))
        f = suivi.exporter(self.p)
        for n in range(11):
            if self.p.etat().get("etapes", {}).get(str(n), {}).get("etat") != "fait":
                suivi.etape(self.p, n, "fait", "mode sans Claude")
        return "export", "Site construit : %d pages, %.2f Mo. Archive : %s" % (r["pages"], r["octets"] / 1e6, f.name)


def slug_fichier(x):
    return re.sub(r"[^A-Za-z0-9-]", "", x)


class Champs(dict):
    """Les champs d'un formulaire ; multi(nom) pour les cases à cocher."""

    def __init__(self, brut):
        d = urllib.parse.parse_qs(brut, keep_blank_values=True)
        super().__init__({k: v[-1] for k, v in d.items()})
        self.tous = d

    def multi(self, k):
        return self.tous.get(k, [])


def traiter(projet, ecran, q, poste, message=""):
    """→ ("page", html) ou ("aller", écran, message)"""
    if ecran not in dict(ECRANS):
        raise Erreur("Écran inconnu.")
    x = Ecrans(projet)
    if not x.site and ecran not in ("domaine", "plan"):
        return "aller", "domaine", ""
    if poste:
        try:
            r = getattr(x, "post_" + ecran)(q)
        except Erreur as err:
            x = Ecrans(projet)      # on rend à l'utilisateur ce qu'il venait de saisir
            saisi = json.dumps(q.tous, ensure_ascii=False).replace("<", "\\u003c")
            return "page", x.cadre(ecran, getattr(x, "get_" + ecran)(q) + "<script>var SAISI=" + saisi + ";</script>", e(err), True)
        if r[0] in dict(ECRANS):
            return "aller", r[0], r[1]
        return "page", x.cadre(ecran, r[0], e(r[1]))
    corps = getattr(x, "get_" + ecran)(q)
    t = TRAVAUX.get((projet.nom, "tri" if ecran in ("cours", "annales") else ecran))
    enc = t and not (t["fini"] if isinstance(t, dict) else t.fini)
    return "page", x.cadre(ecran, corps, e(message), relance=4 if enc else 0)
