"""Génération de toutes les pages du site à partir des données du projet."""
import datetime
import hashlib
import json
import re
import shutil

from . import affichage
from .donnees import GABARITS, Erreur, ecrire, lire_json, ecrire_json, lire_texte, slug
from .liens import adresses
from .regles import hote
from .rendu import e, markdown, md_fichier, page, vignettes

NOMS = {"enonce": "Énoncé", "rapport": "Rapport", "methode": "Méthodes", "corrige": "Corrigé", "video": "▶ Vidéo", "info": "Infos", "autre": "Document"}
ORDRE = list(NOMS)
TYPES_LIB = {"officiel": ("Concours, examens et institutions", "Ils publient leurs propres programmes, épreuves et rapports : ce sont les sources de référence."),
             "universite": ("Universités et établissements", "Cours et documents mis en ligne par des universités, des écoles ou des lycées."),
             "professeur": ("Professeurs", "Cours, exercices et corrigés publiés par des enseignants sur leur propre site."),
             "video": ("Vidéos", "Chaînes et vidéos d'enseignement."),
             "autre": ("Autres sites", "Recueils, revues et sites associatifs.")}

SIGNE = '<span class="vf-legende">&nbsp;« ↗ » : nouvel onglet.</span>'      # visible seulement quand d'autres documents s'affichent à côté (volet.js)
TEXTES = {
    "accueil_surtitre": "", "accueil_titre": "Plateformes et outils pour <em>enseigner et apprendre</em>", "accueil_suite": "",
    "accueil_texte": "Ce site recense, par notion du programme et par épreuve, des ressources choisies et des annales de concours.",
    "groupe": "", "plateformes_texte": "Ressources par notion et annales des concours.",
    "p1_surtitre": "Ressources en ligne", "p1_titre": "Liens des notions <em>du programme</em>", "p1_nom": "Programme par notion",
    "p1_chapeau": "Pour chaque notion du programme officiel : cours, exercices et vidéos.",
    "p2_surtitre": "Annales des concours", "p2_titre": "<em>Annales</em> des concours", "p2_nom": "Annales des concours",
    "p2_chapeau": "Énoncés officiels, corrigés et rapports de jury, classés par notion du programme ou par année.",
    "avertissement": "<strong>Avant de cliquer.</strong> Ces pages recensent des ressources triées par notion et par épreuve. Ne constituant pas un programme de travail, elles laissent au cours et aux travaux dirigés leur rôle de référence : <em>un index se consulte quand on a une question ; il ne se parcourt pas.</em>",
    "filiere": "Filière", "domaine": "Domaine", "banque": "Banque", "vue_ecrits": "Écrits", "sujets_de": "de concours",
    "mention": "Ce site n'héberge aucun des documents recensés : il renvoie par des liens vers les sites qui les publient, qui en gardent tous les droits. Ce référencement n'emporte ni partenariat ni approbation de leur part. Un auteur peut demander le retrait d'un lien.",
}
UTILISATION = """titre: Bien utiliser ces plateformes
desc: à quoi sert le recensement, et comment s'en servir.

## Ce que l'on y trouve

Le **programme par notion** suit le programme officiel, chapitre par chapitre : pour chaque notion, des cours, des exercices et des vidéos choisis. Les **annales** présentent une ligne par épreuve, avec l'énoncé, le rapport du jury et, quand il existe, le corrigé.

## Comment s'en servir

- Partir d'une question précise : une notion mal comprise, un type d'exercice, une épreuve à préparer.
- Chercher d'abord dans le cours reçu ; le recensement vient en complément, pas à la place.
- Traiter un sujet en temps limité avant d'ouvrir le corrigé, puis lire le rapport du jury.
- Le bouton ☾ / ☀ change le thème.

{{affichage}}
"""
# ce que vaut {{affichage}} dans une page d'informations
ONGLET = "Chaque document s'ouvre dans un nouvel onglet, sur le site qui le publie."
A_COTE = """## Lire un document à côté de la page

Sur un ordinateur, ou une tablette tenue en largeur, un document s'affiche à droite de la page, qui reste à la même ligne.

- Le document suivant prend sa place. Sur un écran large, le premier reste et le second seul est remplacé ; le bouton **Garder** permet d'en ajouter un troisième. Trois documents au plus, dont une seule vidéo.
- Un corrigé, un rapport ou une vidéo s'ouvre avec l'énoncé de son épreuve.
- **Replier le site** donne toute la largeur aux documents ; la bande de gauche rend le site. Les barres orange règlent les largeurs, un double clic rend celles d'origine.
- **Fermer**, **Tout fermer**, la touche Échap ou le bouton « Précédent » du navigateur ramènent à la page.
- Le signe **↗** annonce un nouvel onglet : le site qui publie le document n'autorise pas cet affichage. Sur téléphone, tous les documents s'ouvrent dans un nouvel onglet."""
METHODOLOGIE = """titre: Méthodologie
desc: comment les sources sont choisies et les concordances établies.

## Choix des documents

Les documents viennent d'abord des sites officiels, puis des universités et établissements, puis des sites personnels d'enseignants. Seuls sont retenus des documents en accès libre, en liaison sécurisée (https), lisibles sans compte ni téléchargement imposé.

## Concordances entre notions et annales

{concordances}

## Contrôle des liens

Les liens sont contrôlés chaque semaine ; un document disparu est remplacé ou retiré.
"""


def js(o):
    return json.dumps(o, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")


class Generateur:
    def __init__(self, projet):
        self.p = projet
        self.site = projet.site()
        self.cote = self.site.get("affichage") != "onglet"      # documents à côté de la page (volet.js)
        self.t = dict(TEXTES, **self.site.get("textes", {}))
        auto = "sans_notion_auto" in projet.etat()      # rattachements faits par l'outil seul, d'après le vocabulaire : le site le dit
        self.t.setdefault("concordances", "Concordances établies par un programme, d'après le vocabulaire des énoncés" if auto else "Concordances établies par lecture des énoncés, à l'aide d'une intelligence artificielle")
        self.ecr = " écrites" if self.t["vue_ecrits"] == "Écrits" else ""
        self.rap = ", rapports de jury" if any(o["nature"] == "rapport" for o in projet.table("documents")) else ""
        self.progs = projet.programmes(self.site)
        self.fil = {f["id"]: f for f in self.site["filieres"]}
        self.dom = {d["id"]: d for d in self.site["domaines"]}
        self.bq = {b["id"]: b for b in self.site["banques"]}
        self.src = {o["id"]: o for o in projet.table("sources")}
        self.res = [o for o in projet.table("ressources") if o["etat"] != "retire"]
        self.docs = {}
        for o in projet.table("documents"):
            if o["etat"] != "retire":
                self.docs.setdefault(o["epreuve"], []).append(o)
        eps = [o for o in projet.table("epreuves") if self.docs.get(o["id"])]
        rang = {b["id"]: i for i, b in enumerate(self.site["banques"])}
        # tri : année décroissante, puis ordre des banques de site.json, puis ordre du fichier
        self.eps = [o for _, o in sorted(enumerate(eps), key=lambda x: (-int(x[1]["annee"] or 0), rang.get(x[1]["banque"], 99), x[0]))]
        self.ep = {o["id"]: o for o in self.eps}
        self.conc = [o for o in projet.table("concordances") if o["epreuve"] in self.ep]
        self.analyses = projet.analyses()
        self.volets = projet.json("volets.json", {}) or {}
        self.adresses = lire_json(projet.donnees / "adresses.json", {})
        self.adresses_connues = set(self.adresses)
        self.faits = {}
        self.ordre_dom = [d["id"] for d in self.site["domaines"]]
        # chapitres uniques (un chapitre partagé par deux filières n'a qu'une page)
        self.chap = {}
        for (f, d), pr in self.progs.items():
            for c in pr.get("chapitres", []):
                self.chap.setdefault(c["id"], dict(c, filiere=f, domaine=d))
        self.de_notion = {n["id"]: c["id"] for c in self.chap.values() for n in c.get("notions", [])}

    # ── adresses : fixées une fois pour toutes dans donnees/adresses.json ──
    def adresse(self, cle, voulue):
        if cle not in self.adresses:
            prises = set(self.adresses.values())
            a, n = voulue, 2
            while a in prises:
                a = voulue.replace(".html", "-%d.html" % n)
                n += 1
            self.adresses[cle] = a
        return self.adresses[cle]

    def a_chap(self, cid):
        c = self.chap[cid]
        return self.adresse("chap:" + cid, "chapitres/%s.html" % slug("%s %s %s" % (c["filiere"], c["domaine"], c["titre"]), 90))

    def a_ses(self, b, f, a):
        return self.adresse("session:%s|%s|%s" % (b, f, a), "epreuves/%s.html" % slug("%s %s %s" % (b, f, a) if len(self.fil) > 1 else "%s %s" % (b, a)))

    def a_hub(self, b, f):
        return self.adresse("banque:%s|%s" % (b, f), "epreuves/%s.html" % slug("%s %s" % (b, f) if len(self.fil) > 1 else b))

    def poser(self, chemin, texte):
        self.faits[chemin] = texte

    # ── menus ──
    def menu(self, ici, retour=None, autres=()):
        m = [("🏠 Index", None if ici == "index" else "index.html", "Index du site")]
        if retour:
            m.append(retour)
        m += list(autres)
        if self.src:
            m.append(("Sources", None if ici == "sources" else "sources.html", "Les sites qui publient ces documents"))
        return m

    def infos_menu(self):
        return [(i["menu"], i["id"] + ".html", i["titre"]) for i in self.infos if i.get("menu")]

    # ── données pour le navigateur ──
    def donnees_js(self):
        s = self.site
        site = {"filieres": [{k: f[k] for k in ("id", "nom", "court", "inclut") if k in f} for f in s["filieres"]],
                "domaines": [{k: d[k] for k in ("id", "nom", "moyen", "court") if k in d} for d in s["domaines"]],
                "banques": [{k: b[k] for k in ("id", "nom", "court", "couleur") if k in b} for b in s["banques"]],
                "types": s["types_ressources"], "vueNotion": bool(self.conc), "defaut": s.get("filiere_annales", ""),
                "ecrits": self.t["vue_ecrits"], "banque": self.t["banque"], "conc": self.t["concordances"]}
        prog = {}
        for (f, d), pr in self.progs.items():
            off = pr.get("officiel") or {}
            prog[f + "|" + d] = {"off": {"u": off["url"], "t": off.get("titre", "")} if off.get("url") else None,
                                 "ch": [{"i": c["id"], "n": str(c.get("num", "")), "t": c["titre"], "p": c.get("partie", ""), "u": self.a_chap(c["id"]).split("/")[-1],
                                         "no": [[n["id"], n["titre"]] for n in c.get("notions", [])]} for c in pr["chapitres"]]}
        res = {}
        for o in self.res:
            for c in o["cible"].split():
                res.setdefault(c, {}).setdefault(o["type"], []).append([o["libelle"], o["url"], self.src.get(o["source"], {}).get("nom", "")] + ([o["note"]] if o["note"] else []))
        ep = []
        for o in self.eps:
            L = sorted(self.docs[o["id"]], key=lambda x: ORDRE.index(x["nature"]) if x["nature"] in ORDRE else 9)
            ep.append({"i": o["id"], "a": o["annee"], "b": o["banque"], "e": o["epreuve"], "f": "*" if o["filieres"] == "*" else o["filieres"].split(),
                       "d": "*" if o["domaines"] == "*" else o["domaines"].split(), "v": "o" if o["vue"] == "oraux" else "e", "s": o["sujet"],
                       "doc": [[x["nature"], x["libelle"], "" if x["etat"] == "disparu" else x["url"]] + ([x["note"]] if x["note"] else []) for x in L]})
        cc = {}
        for o in self.conc:
            c = self.de_notion.get(o["chapitre"])
            cc.setdefault(c or o["chapitre"], []).append([o["epreuve"], o["theme"]] + ([o["chapitre"]] if c else []))
        ana = {"%s|%s|%s" % k: v for k, v in self.analyses.items()}
        for nom, var, val in (("site", "SITE", site), ("programme", "PROG", prog), ("ressources", "RES", res), ("epreuves", "EP", ep),
                              ("concordances", "CC", cc), ("analyses", "ANA", ana), ("volets", "VOL", {k: v for k, v in self.volets.items() if k in self.ep})):
            self.poser("donnees/%s.js" % nom, "window.%s=%s;\n" % (var, js(val)))
        if self.cote:
            self.poser("donnees/affichage.js", "window.AFF=%s;\n" % js(affichage.pour_le_site(self.p, self.site)))

    def scripts(self, dernier):
        v = self.site["_v"]
        noms = ["donnees/" + x for x in ("site", "programme", "ressources", "epreuves", "concordances", "analyses", "volets")]
        if dernier == "annales":
            noms.remove("donnees/ressources")
        return "".join('<script src="%s.js?v=%s"></script>\n' % (n, v) for n in noms + ["js/commun", "js/" + dernier]) + self.script_volet()

    def script_volet(self, base=""):
        """Documents à côté de la page : en dernier, après les programmes de la page."""
        v = self.site["_v"]
        return "".join('<script src="%s%s.js?v=%s"></script>\n' % (base, n, v) for n in ("donnees/affichage", "js/volet")) if self.cote else ""

    def fin(self):
        """Fin des pages fixes (chapitres/, epreuves/)."""
        return "<script>document.documentElement.classList.add('pret');</script>\n" + self.script_volet("../")

    def avert(self):
        return ('<aside class="avert" id="avertUsage" hidden><button class="avert-x" type="button" title="Masquer cet avertissement" aria-label="Masquer cet avertissement">&times;</button>'
                '<p>%s</p><p class="avert-cta"><a href="utilisation.html">Bien utiliser ces plateformes &rarr;</a></p></aside>\n'
                "<script>(function(){var m=false;try{m=localStorage.getItem('avertUsageMasque')==='1';}catch(e){}if(!m)document.getElementById('avertUsage').hidden=false;})();</script>\n" % self.t["avertissement"])

    def mention(self):
        return '<p class="mention">%s</p>\n' % self.t["mention"] if self.t["mention"] else ""

    # ── P1 et P2 ──
    def plateformes(self):
        t, s = self.t, self.site
        ret = ("↑ Plateformes", "index.html#programme-par-notion", "Remonter aux plateformes")
        corps = """<div class="p1"><div class="selector-bar"><div class="selector-inner">
<div class="field filField"><label for="filiere">%s</label><select id="filiere"></select></div>
<div class="field domField" id="domField"><span class="lab" id="dl">%s</span><div class="seg" id="domaine" role="group" aria-labelledby="dl"></div></div>
<div class="prog-actions"><span class="count-pill" id="countPill"></span>
<a class="prog-off" id="progOff" target="_blank" rel="noopener" hidden><span class="lg">Programme officiel</span><span class="ct">Programme</span> <span class="po-ext">↗</span></a>
%s%s<button type="button" class="prog-off" id="btnEcrits" aria-expanded="false" hidden><span class="lg">Analyse des %s</span><span class="ct">%s</span></button>
<button type="button" class="prog-off" id="btnOraux" aria-expanded="false" hidden><span class="lg">Synthèse des oraux</span><span class="ct">Oraux</span></button>
</div></div></div>
<main class="vive"><div class="legend">%s<span class="vf-legende">↗ nouvel onglet</span></div><div id="content"></div><noscript><p>Cette page nécessite JavaScript.</p></noscript></main></div>
<aside id="volet" hidden aria-label="Analyse des épreuves"></aside>
%s""" % (e(t["filiere"]), e(t["domaine"]), '<a class="prog-off" id="versAnnales" href="annales.html">Annales</a>\n' if self.eps else "",
          '<a class="prog-off" id="versChapitres" href="chapitres/index.html"><span class="lg">Annales par chapitre</span><span class="ct">Par chapitre</span></a>\n' if self.conc else "",
          "écrits" if self.ecr else "épreuves", e(t["vue_ecrits"]),
          "".join('<span><span class="dot" style="--c:var(--%s)"></span> %s</span>' % (e(x["couleur"]), e(x["nom"])) for x in s["types_ressources"] if any(o["type"] == x["id"] for o in self.res)),
          self.mention())
        self.poser("notions.html", page(s, "notions.html", "%s — %s" % (t["p1_nom"], s["nom"]), corps, t["p1_chapeau"],
                   self.menu("notions", ret, [("Utilisation", "utilisation.html", "")] + self.infos_menu() + ([("Annales", "annales.html", "")] if self.eps else [])),
                   "", e(t["p1_surtitre"]), t["p1_titre"], e(t["p1_chapeau"]), self.avert(), self.scripts("notions")))
        if not self.eps:
            return
        ret = ("↑ Plateformes", "index.html#annales-des-concours", "Remonter aux plateformes")
        corps = """<div class="selector-bar"><div class="selector-inner">
<div class="field filField"><label for="filiere">%s</label><select id="filiere"></select></div>
<div class="field domField" id="domField"><span class="lab" id="dl">%s</span><div class="seg" id="domaine" role="group" aria-labelledby="dl"></div></div>
<div class="field affField" id="affField"><span class="lab" id="al">Affichage</span><div class="seg" id="affichage" role="group" aria-labelledby="al"></div></div>
<div class="prog-actions"><span class="count-pill" id="countPill"></span>
<a class="prog-off" id="progOff" target="_blank" rel="noopener" hidden><span class="lg">Programme officiel</span><span class="ct">Programme</span> <span class="po-ext">↗</span></a>
<a class="prog-off" id="versNotions" href="notions.html">Notions</a>
<a class="prog-off" id="versEpreuves" href="epreuves/index.html">Par année</a>
</div></div></div>
<div class="filter-row"><div class="field"><label for="banque">%s</label><select id="banque"></select></div>
<div class="field grow"><label for="recherche">Recherche</label><input id="recherche" type="search" placeholder="notion, %s, épreuve…" autocomplete="off" /></div>
<button type="button" class="filter-btn" id="effacer">Réinitialiser</button></div>
<main class="vive"><div id="content"></div><noscript><p>Cette page nécessite JavaScript ; les <a href="epreuves/index.html">annales par année</a> s'en passent.</p></noscript></main>
<aside id="volet" hidden aria-label="Analyse des épreuves"></aside>
%s""" % (e(t["filiere"]), e(t["domaine"]), e(t["banque"]), e(t["banque"].lower()), self.mention())
        self.poser("annales.html", page(s, "annales.html", "%s — %s" % (t["p2_nom"], s["nom"]), corps, t["p2_chapeau"],
                   self.menu("annales", ret, [("Utilisation", "utilisation.html", "")] + self.infos_menu() + [("Notions", "notions.html", "")]),
                   "", e(t["p2_surtitre"]), t["p2_titre"], e(t["p2_chapeau"]), self.avert(), self.scripts("annales")))

    # ── boutons d'une épreuve, pages statiques ──
    def boutons(self, o):
        L = sorted(self.docs[o["id"]], key=lambda x: ORDRE.index(x["nature"]) if x["nature"] in ORDRE else 9)
        nb, vu, h = {}, {}, ""
        for x in L:
            nb[x["nature"]] = nb.get(x["nature"], 0) + 1
        for x in L:
            k = x["nature"]
            vu[k] = vu.get(k, 0) + 1
            if k == "video" and nb[k] > 1:
                if vu[k] == 1:
                    h += '<details class="vidmenu"><summary class="lnk n-video">▶ Vidéos (%d)</summary><div class="vidmenu-list">%s</div></details>' % (
                        nb[k], "".join('<a href="%s" target="_blank" rel="noopener">%s</a>' % (e(y["url"]), e(y["libelle"] or y["note"] or "Vidéo")) for y in L if y["nature"] == "video"))
                continue
            lib = x["libelle"] or (("Cor.%d" % vu[k]) if k == "corrige" and nb[k] > 1 else NOMS[k] + (" %d" % vu[k] if nb[k] > 1 else ""))
            if x["etat"] == "disparu":
                h += '<span class="lnk lnk-off">%s</span>' % e(lib)
            else:
                h += '<a class="lnk n-%s" href="%s" target="_blank" rel="noopener"%s>%s</a>' % (k, e(x["url"]), ' title="%s"' % e(x["note"]) if x["note"] else "", e(lib))
        return h

    def tr(self, o):
        """Début de la ligne d'une épreuve ; data-nom : ce que dit la barre d'un document ouvert à côté."""
        return '<tr data-nom="%s"%s>' % (e(" · ".join(x for x in (self.titre_ep(o), o["epreuve"]) if x)), ' class="oral"' if o["vue"] == "oraux" else "")

    def titre_ep(self, o, annee=True):
        return "%s%s" % (self.bq.get(o["banque"], {}).get("nom", o["banque"]), (" " + o["annee"]) if annee else "")

    def fils_de(self, o):
        return list(self.fil) if o["filieres"] == "*" else [f for f in o["filieres"].split() if f in self.fil]

    def doms_de(self, o):
        return list(self.dom) if o["domaines"] == "*" else [d for d in o["domaines"].split() if d in self.dom]

    # ── annales par chapitre ──
    def pages_chapitres(self):
        if not self.conc:
            return
        par = {}
        for o in self.conc:
            par.setdefault(self.de_notion.get(o["chapitre"], o["chapitre"]), []).append(o)
        s = self.site
        total, de = 0, self.t["sujets_de"]
        index = ""
        for (f, d), pr in self.progs.items():
            li = ""
            for c in pr["chapitres"]:
                cid = c["id"]
                if cid not in par:
                    continue
                total += 1
                th = {}
                for o in par[cid]:
                    th.setdefault(o["epreuve"], []).append(o["theme"])
                li += '<li><a href="%s">%s%s</a> <span class="ens-sub">(%d sujet%s)</span></li>' % (
                    e(self.a_chap(cid).split("/")[-1]), e(str(c.get("num", "")) + ". " if c.get("num") else ""), e(c["titre"]), len(th), "s" if len(th) > 1 else "")
                if self.chap[cid]["filiere"] != f or self.a_chap(cid) in self.faits:
                    continue
                L = sorted((self.ep[i] for i in th), key=lambda o: -int(o["annee"]))
                ans = [o["annee"] for o in L]
                per = ans[-1] if ans[-1] == ans[0] else "%s-%s" % (ans[-1], ans[0])
                bqs = ", ".join(dict.fromkeys(self.titre_ep(o, False) for o in L))
                lig = "".join('%s<th scope="row">%s</th><td data-l="Épreuve">%s</td><td data-l="Sujet traité">%s</td><td data-l="Documents">%s</td></tr>' % (
                    self.tr(o), e(self.titre_ep(o)), e(o["epreuve"]), e(" ; ".join(dict.fromkeys(x for x in th[o["id"]] if x)) or o["sujet"]), self.boutons(o)) for o in L)
                ses = dict.fromkeys((o["banque"], ff, o["annee"]) for o in L if o["vue"] == "ecrits" for ff in self.fils_de(o)[:1])
                desc = "%s (%s) : %d sujet%s %s portant sur cette notion (%s, %s), avec énoncés%s et corrigés." % (
                    c["titre"], self.dom[d]["nom"], len(L), "s" if len(L) > 1 else "", de, bqs, per, self.rap.replace(" de jury", ""))
                corps = """<main><section class="ens-panel"><h2>Cours, exercices et vidéos sur cette notion</h2><p>Les ressources rattachées à « %s » sont réunies dans <a href="../notions.html?f=%s&amp;d=%s&amp;c=%s">%s</a> (la page s'ouvre sur cette notion).%s</p></section>
<section class="ens-panel"><h2>Sujets %s portant sur cette notion</h2><p class="ens-sub">%s ; une erreur reste possible (voir la <a href="../methodologie.html">méthodologie</a>).%s</p>
<table class="ann-table"><thead><tr><th scope="col">%s</th><th scope="col">Épreuve</th><th scope="col">Sujet traité</th><th scope="col">Documents</th></tr></thead><tbody>%s</tbody></table></section>
%s</main>
""" % (e(c["titre"]), e(f), e(d), e(cid), e(self.t["p1_nom"]),
       (" Le chapitre comprend : " + e(" ; ".join(n["titre"] for n in c["notions"][:12])) + ".") if c.get("notions") else "", e(de), e(self.t["concordances"]), SIGNE, "Concours" if de == "de concours" else e(self.t["banque"]), lig,
       '<section class="ens-panel"><h2>Ces épreuves, année par année</h2><ul class="year-list">%s</ul></section>\n' % "".join(
           '<li><a href="../%s">%s %s</a></li>' % (e(self.a_ses(b, ff, a)), e(self.bq[b]["nom"]), e(a)) for b, ff, a in ses) if ses else "")
                ch = self.a_chap(cid)
                self.poser(ch, page(s, ch, "%s — %s — sujets %s" % (c["titre"], self.dom[d]["nom"], de), corps, desc,
                           self.menu("chap", ("Plateformes", "index.html#annales-par-chapitre", ""), [("↑ Notions", "notions.html", "Remonter à la plateforme")]),
                           "page", e(("%s · " % self.fil[f]["nom"] if len(self.fil) > 1 else "") + self.dom[d]["nom"]), "<em>%s</em>" % e(c["titre"]), e(desc), scripts=self.fin()))
            if li:
                off = (pr.get("officiel") or {}).get("url")
                index += '<section class="ens-panel" id="a-%s-%s"><h2>%s%s</h2>%s<ul>%s</ul></section>\n' % (
                    e(f), e(d), e(("%s — " % self.fil[f]["nom"] if len(self.fil) > 1 else "") + self.dom[d]["nom"]),
                    ' <a class="lnk-sec" href="%s" target="_blank" rel="noopener" title="Programme officiel — %s">programme officiel <span class="po-ext">↗</span></a>' % (e(off), e(("%s · " % self.fil[f]["nom"] if len(self.fil) > 1 else "") + self.dom[d]["nom"])) if off else "", "", li)
        self.nb_chapitres = total
        ch = "chapitres/index.html"
        self.poser(ch, page(s, ch, "Annales par chapitre du programme — %s" % s["nom"],
                   '<main><div class="intro-notion"><p>Une fiche par chapitre du programme : elle réunit les sujets %s qui portent sur ce chapitre. %s ; une erreur reste possible (voir la <a href="../methodologie.html">méthodologie</a>). Pour les cours, exercices et vidéos, voir <a href="../notions.html">%s</a>.</p></div>%s</main>\n' % (e(de), e(self.t["concordances"]), e(self.t["p1_nom"]), index),
                   "Sujets %s classés par chapitre du programme." % de,
                   self.menu("chap", ("Plateformes", "index.html#annales-par-chapitre", ""), [("↑ Notions", "notions.html", "")]),
                   "page", "Programme officiel", "<em>Annales</em> par chapitre du programme", e("%d fiches de chapitre, %d rattachements d'épreuves." % (total, len(self.conc))), scripts=self.fin()))

    # ── annales par filière et année ──
    def pages_epreuves(self):
        ecr = [o for o in self.eps if o["vue"] == "ecrits"]
        if not ecr:
            return
        s = self.site
        groupes = {}
        for o in ecr:
            for f in self.fils_de(o):
                groupes.setdefault(f, {}).setdefault(o["banque"], {}).setdefault(o["annee"], []).append(o)
        conc_ep = {}
        for o in self.conc:
            c = self.de_notion.get(o["chapitre"], o["chapitre"])
            conc_ep.setdefault(o["epreuve"], {}).setdefault(c, 1)
        self.nb_sessions, idx = 0, ""
        ret = ("Plateformes", "index.html#annales-par-filiere", "")
        for f in [x for x in self.fil if x in groupes]:
            bloc = ""
            nf = self.fil[f]["nom"] if len(self.fil) > 1 else ""
            for b in [x for x in self.bq if x in groupes[f]]:
                nb = (self.bq[b]["nom"] + " " + nf).strip()
                ses = groupes[f][b]
                ans = sorted(ses, reverse=True)
                per = ans[0] if len(ans) == 1 else "%s-%s" % (ans[-1], ans[0])
                hub = self.a_hub(b, f)
                bloc += '<h3>%s <a class="lnk-hub" href="%s">épreuve par épreuve</a></h3><ul class="year-list">%s</ul>' % (
                    e(self.bq[b]["nom"]), e(hub.split("/")[-1]), "".join('<li><a href="%s">%s</a></li>' % (e(self.a_ses(b, f, a).split("/")[-1]), e(a)) for a in ans))
                # pages de session
                for a in ans:
                    self.nb_sessions += 1
                    ch = self.a_ses(b, f, a)
                    L = ses[a]
                    nots = {}
                    for o in L:
                        for c in conc_ep.get(o["id"], {}):
                            if c in self.chap:
                                nots.setdefault(self.chap[c]["domaine"], {})[c] = 1
                    h_not = "".join("<h3>%s</h3><ul>%s</ul>" % (e(self.dom[d]["nom"]), "".join(
                        '<li><a href="../notions.html?f=%s&amp;d=%s&amp;c=%s">%s</a> <a class="lnk-sec" href="../%s">sujets sur cette notion</a></li>' % (
                            e(self.chap[c]["filiere"]), e(d), e(c), e(self.chap[c]["titre"]), e(self.a_chap(c))) for c in nots[d])) for d in self.ordre_dom if d in nots)
                    suj = any(o["sujet"] for o in L)
                    corps = """<main><section class="ens-panel"><h2>Épreuves%s</h2><table class="ann-table"><thead><tr><th scope="col">Épreuve</th><th scope="col">Domaine</th>%s<th scope="col">Documents</th></tr></thead><tbody>%s</tbody></table>
<p class="ens-sub">%s</p></section>
%s<section class="ens-panel"><h2>Autres sessions</h2><ul class="year-list">%s</ul></section></main>
""" % (self.ecr, '<th scope="col">Sujet</th>' if suj else "", "".join('%s<th scope="row"><a href="../annales.html?f=%s&amp;d=%s&amp;e=%s">%s</a></th><td data-l="Domaine">%s</td>%s<td data-l="Documents">%s</td></tr>' % (
                        self.tr(o), e(f), e((self.doms_de(o) or [""])[0]), e(o["id"]), e(o["epreuve"] or self.bq[b]["nom"]), e(", ".join(self.dom[d].get("moyen") or self.dom[d]["nom"] for d in self.doms_de(o))), '<td data-l="Sujet">%s</td>' % e(o["sujet"]) if suj else "", self.boutons(o)) for o in L), ("Les documents restent sur les sites qui les publient ; sur un ordinateur, ils s'affichent à droite de la page." if self.cote else "Les documents s'ouvrent sur les sites qui les publient.") + SIGNE,
                       '<section class="ens-panel"><h2>Notions du programme abordées</h2><p class="ens-sub">%s (voir la <a href="../methodologie.html">méthodologie</a>).</p>%s</section>\n' % (e(self.t["concordances"]), h_not) if h_not else "",
                       "".join('<li><a href="%s">%s</a></li>' % (e(self.a_ses(b, f, x).split("/")[-1]), e(x)) for x in ans if x != a) or "<li>—</li>")
                    desc = "Épreuves%s %s %s : %s. Énoncés%s et corrigés." % (self.ecr, nb, a, ", ".join(o["epreuve"] for o in L)[:180], self.rap)
                    self.poser(ch, page(s, ch, "Annales %s %s" % (nb, a), corps, desc, self.menu("ep", ret, [("↑ Annales", "annales.html", "Remonter à la plateforme")]),
                               "page", '<a href="%s">%s</a> · %s' % (e(hub.split("/")[-1]), e(nb), e(a)), "<em>Annales %s %s</em>" % (e(nb), e(a)), e(desc), scripts=self.fin()))
                # page de banque : épreuve par épreuve
                fam = {}
                for a in ans:
                    for o in ses[a]:
                        fam.setdefault(o["epreuve"] or self.bq[b]["nom"], []).append(o)
                cle = {n: (min([self.ordre_dom.index(d) for d in self.doms_de(L[0])] or [9]), -int(L[0]["annee"])) for n, L in fam.items()}
                corps = "<main>" + "".join(
                    '<section class="ens-panel" id="a-%s"><h2>%s</h2><table class="ann-table"><thead><tr><th scope="col">Session</th>%s<th scope="col">Documents</th></tr></thead><tbody>%s</tbody></table></section>\n' % (
                        slug(n), e(n), '<th scope="col">Sujet</th>' if any(o["sujet"] for o in fam[n]) else "", "".join('%s<th scope="row"><a href="%s">%s</a></th>%s<td data-l="Documents">%s</td></tr>' % (
                            self.tr(o), e(self.a_ses(b, f, o["annee"]).split("/")[-1]), e(o["annee"]), '<td data-l="Sujet">%s</td>' % e(o["sujet"]) if any(y["sujet"] for y in fam[n]) else "", self.boutons(o)) for o in fam[n])) for n in sorted(fam, key=lambda n: cle[n])) + "</main>\n"
                desc = "Toutes les épreuves%s %s (%s), épreuve par épreuve : énoncés%s et corrigés." % (self.ecr, nb, per, self.rap)
                self.poser(hub, page(s, hub, "Annales %s (%s)" % (nb, per), corps, desc, self.menu("ep", ret, [("↑ Annales", "annales.html", "")]),
                           "page", e("%s · %s" % (nb, per)), "<em>Annales %s</em>" % e(nb), e(desc) + SIGNE, scripts=self.fin()))
            idx += '<section class="ens-panel" id="a-%s">%s%s</section>\n' % (e(f), "<h2>%s</h2>" % e(nf) if nf else "", bloc)
        ch = "epreuves/index.html"
        self.poser(ch, page(s, ch, "%s par année — %s" % (self.t["p2_nom"], s["nom"]), '<main><div class="intro-notion"><p>Une page par session et une page par %s, épreuve par épreuve. Pour chercher par notion%s, voir <a href="../annales.html">%s</a>.</p></div>%s</main>\n' % (e(self.t["banque"].lower()), " ou consulter les oraux" if any(o["vue"] == "oraux" for o in self.ep.values()) else "", e(self.t["p2_nom"]), idx),
                   "Annales par banque, épreuve et année.", self.menu("ep", ret, [("↑ Annales", "annales.html", "")]), "page", e(self.t["vue_ecrits"]), "<em>Annales</em> par %s et année" % e(self.t["filiere"].lower()) if len(self.fil) > 1 else "<em>Annales</em> par année",
                   e("%d épreuves%s, %d sessions." % (len(ecr), self.ecr, self.nb_sessions))))

    # ── informations ──
    def lire_infos(self):
        self.infos = []
        textes = {"utilisation": UTILISATION, "methodologie": METHODOLOGIE.replace("{concordances}", self.t["concordances"] + ". Une erreur reste possible.")}
        d = self.p.donnees / "infos"
        if d.is_dir():
            for f in sorted(d.glob("*.md")):
                textes[f.stem] = lire_texte(f)
        for k, t in textes.items():
            tete, corps = md_fichier(t.replace("{{affichage}}", A_COTE if self.cote else ONGLET))
            self.infos.append(dict(tete, id=k, corps=corps, titre=tete.get("titre", k), desc=tete.get("desc", "")))
        rang = {"utilisation": 0, "methodologie": 1}
        self.infos.sort(key=lambda i: (float(i.get("ordre", rang.get(i["id"], 5))), i["titre"]))

    def calendrier(self):
        L = [o for o in self.p.table("calendrier") if re.fullmatch(r"\d{4}-\d\d-\d\d", o["debut"])]
        if not L:
            return ""

        def j(x):
            return datetime.date(*map(int, x.split("-")))
        MOIS = ["janv.", "févr.", "mars", "avril", "mai", "juin", "juil.", "août", "sept.", "oct.", "nov.", "déc."]
        for o in L:
            o["d"], o["f"] = j(o["debut"]), j(o["fin"] or o["debut"])
        deb = min(o["d"] for o in L).replace(day=1)
        fin = max(o["f"] for o in L)
        fin = (fin.replace(day=28) + datetime.timedelta(days=4)).replace(day=1)
        tot = (fin - deb).days
        mois, x = "", deb
        while x < fin:
            mois += '<span style="left:%.2f%%">%s</span>' % (100 * (x - deb).days / tot, MOIS[x.month - 1])
            x = (x.replace(day=28) + datetime.timedelta(days=4)).replace(day=1)

        def dt(x):
            return "%d%s %s %d" % (x.day, "er" if x.day == 1 else "", MOIS[x.month - 1], x.year)
        h, tab = "", ""
        for o in sorted(L, key=lambda o: (o["d"], o["banque"])):
            b = self.bq.get(o["banque"], {"nom": o["banque"], "couleur": "gris"})
            quand = dt(o["d"]) if o["d"] == o["f"] else "du %s au %s" % (dt(o["d"]), dt(o["f"]))
            h += '<div class="cal-l"><span><b>%s</b> %s</span><div class="cal-p"><i title="%s" style="--c:var(--bq-%s);left:%.2f%%;width:%.2f%%"></i></div></div>' % (
                e(b["nom"]), e(o["evenement"]), e(quand), e(b.get("couleur", "gris")), 100 * (o["d"] - deb).days / tot, 100 * ((o["f"] - o["d"]).days + 1) / tot)
            tab += '<tr><th scope="row">%s</th><td data-l="Étape">%s</td><td data-l="Dates">%s</td><td data-l="Source">%s</td></tr>' % (
                e(b["nom"]), e(o["evenement"]), e(quand), '<a href="%s" target="_blank" rel="noopener">site officiel</a>' % e(o["url"]) if o["url"] else "")
        return '<div class="cal"><div class="cal-mois">%s</div>%s</div><div class="tw"><table class="ann-table"><thead><tr><th scope="col">%s</th><th scope="col">Étape</th><th scope="col">Dates</th><th scope="col">Source</th></tr></thead><tbody>%s</tbody></table></div>' % (mois, h, e(self.t["banque"]), tab)

    def pages_infos(self):
        for i in self.infos:
            ch = self.adresse("info:" + i["id"], i["id"] + ".html")
            corps = "<main>%s</main>\n" % markdown(i["corps"], "", {"calendrier": self.calendrier()})
            self.poser(ch, page(self.site, ch, "%s — %s" % (i["titre"], self.site["nom"]), corps, i["desc"],
                       self.menu("info", ("↑ Informations", "index.html#%s" % i["id"], "Remonter aux informations"), [("Notions", "notions.html", "")] + ([("Annales", "annales.html", "")] if self.eps else [])),
                       "page", e(i.get("surtitre", "Informations")), "<em>%s</em>" % e(i["titre"]), e(i["desc"][:1].upper() + i["desc"][1:])))

    def page_sources(self):
        if not self.src:
            return
        cpt = {}
        for o in self.res:
            cpt.setdefault(o["source"], {"p": set(), "d": set(), "u": set()})
            x = cpt[o["source"]]
            x["p"].add("Notions")
            x["u"].add(o["url"])
            for c in o["cible"].split():
                cid = self.de_notion.get(c, c)
                if cid in self.chap:
                    x["d"].add(self.chap[cid]["domaine"])
        for i, L in self.docs.items():
            if i in self.ep:
                for o in L:
                    x = cpt.setdefault(o["source"], {"p": set(), "d": set(), "u": set()})
                    x["p"].add("Annales")
                    x["u"].add(o["url"])
                    x["d"].update(self.doms_de(self.ep[i]))
        h = ""
        for t, (titre, chapo) in TYPES_LIB.items():
            L = [o for o in self.src.values() if o["type"] == t and cpt.get(o["id"])]
            L.sort(key=lambda o: (-len(cpt[o["id"]]["u"]), o["nom"].lower()))
            if not L:
                continue
            h += '<section class="ens-panel"><h2>%s <span class="ens-sub">%d</span></h2><p class="ens-sub">%s</p><table class="ann-table"><thead><tr><th scope="col">Site</th><th scope="col">Plateforme</th><th scope="col">Domaines</th><th scope="col">Documents</th></tr></thead><tbody>%s</tbody></table></section>\n' % (
                titre, len(L), chapo, "".join('<tr><th scope="row"><a href="%s" target="_blank" rel="noopener">%s</a>%s<span class="hote">%s</span></th><td data-l="Plateforme">%s</td><td data-l="Domaines">%s</td><td data-l="Documents">%d</td></tr>' % (
                    e(o["url"]), e(o["nom"]), ' <span class="puce puce-off">officiel</span>' if t == "officiel" else "", e(hote(o["url"])),
                    " ".join('<span class="puce">%s</span>' % p for p in sorted(cpt[o["id"]]["p"], reverse=True)),
                    e(", ".join(self.dom[d].get("court") or self.dom[d].get("moyen") or self.dom[d]["nom"] for d in self.ordre_dom if d in cpt[o["id"]]["d"])), len(cpt[o["id"]]["u"])) for o in L))
        nb = len([1 for o in self.src.values() if cpt.get(o["id"])])
        ch = "sources.html"
        self.poser(ch, page(self.site, ch, "Sources — %s" % self.site["nom"], "<main>%s</main>\n%s" % (h, self.mention()), "Les sites d'où proviennent les documents recensés.",
                   self.menu("sources", ("↑ Informations", "index.html#sources", ""), [("Notions", "notions.html", "")] + ([("Annales", "annales.html", "")] if self.eps else [])),
                   "page", "D'où viennent les documents", "Les sites <em>que ce site recense</em>",
                   e("Ce site n'héberge aucun document : il oriente vers ceux que publient les concours, les établissements et les enseignants — %d sites." % nb)))

    # ── QCM ──
    def lire_qcm(self):
        groupes = {}
        d = self.p.donnees / "qcm"
        for f in sorted(d.glob("*.txt")) if d.is_dir() else []:
            lot = {"titre": "", "groupe": "", "q": []}
            q = None
            for no, x in enumerate(lire_texte(f).split("\n"), 1):
                x = x.strip()
                if not x or x.startswith("//"):
                    continue
                m = re.match(r"(titre|groupe|domaine|lot) *: *(.*)", x)
                if m and q is None:
                    lot[m.group(1)] = m.group(2)
                elif x.startswith("Q:"):
                    q = {"t": x[2:].strip(), "r": [], "v": [], "c": "", "n": [], "e": []}
                    lot["q"].append(q)
                elif q is None:
                    raise Erreur("QCM %s, ligne %d : « Q: » attendu" % (f.name, no))
                elif x[0] in "+-" and x[1:2] == " ":
                    if x[0] == "+":
                        q["v"].append(len(q["r"]))
                    q["r"].append(x[2:].strip())
                elif x.startswith("C:"):
                    q["c"] = x[2:].strip()
                elif x.startswith("T:"):
                    q["c"] += " <b>Méthode.</b> " + x[2:].strip()
                elif x.startswith("N:"):
                    q["n"] = x[2:].split()
                elif x.startswith("E:"):
                    q["e"] = x[2:].split()
                else:
                    raise Erreur("QCM %s, ligne %d : ligne non comprise « %s »" % (f.name, no, x[:40]))
            dom = lot.get("domaine") or f.stem.split("--")[0]
            if dom not in self.dom:
                raise Erreur("QCM %s : domaine « %s » inconnu" % (f.name, dom))
            for k, q in enumerate(lot["q"], 1):
                if len(q["r"]) < 2 or not q["v"] or not q["c"]:
                    raise Erreur("QCM %s, question %d : il faut au moins deux réponses, une bonne réponse (+) et une correction (C:)" % (f.name, k))
                # réponses mélangées une fois pour toutes (toujours le même ordre d'une fabrication à l'autre)
                if not any(re.search(r"\b(aucune|toutes|les deux|ci-dessus|précédent)", r, re.I) for r in q["r"]):
                    ordre = sorted(range(len(q["r"])), key=lambda i: hashlib.md5((q["t"] + q["r"][i]).encode("utf-8")).hexdigest())
                    q["v"] = sorted(ordre.index(i) for i in q["v"])
                    q["r"] = [q["r"][i] for i in ordre]
                liens = []
                for n in q.pop("n"):
                    cid = self.de_notion.get(n, n)
                    if cid not in self.chap:
                        raise Erreur("QCM %s, question %d : notion « %s » inconnue" % (f.name, k, n))
                    c = self.chap[cid]
                    liens.append([c["titre"], "notions.html?f=%s&d=%s&c=%s" % (c["filiere"], c["domaine"], cid)])
                for i in q.pop("e"):
                    if i not in self.ep:
                        raise Erreur("QCM %s, question %d : épreuve « %s » inconnue" % (f.name, k, i))
                    o = self.ep[i]
                    liens.append([self.titre_ep(o), "annales.html?f=%s&d=%s&e=%s" % ((self.fils_de(o) or [""])[0], (self.doms_de(o) or [""])[0], i)])
                q["l"] = liens
            groupes.setdefault(dom, {}).setdefault(lot["groupe"] or "Général", []).append({"t": lot["titre"], "q": lot["q"]})
        self.qcm = [{"d": d, "nom": self.dom[d]["nom"], "g": [{"g": g, "lots": groupes[d][g]} for g in groupes[d]]} for d in self.ordre_dom if d in groupes]

    def page_qcm(self):
        if not self.qcm:
            return
        self.poser("donnees/qcm.js", "window.QCM=%s;\n" % js(self.qcm))
        v = self.site["_v"]
        corps = """<main><div class="qh"><h1>QCM d’entraînement</h1><span class="pils" id="qD"></span><span class="pils" id="qG"></span><span class="pils" id="qL"></span></div>
<div class="lb-barre"><span class="pils"><button type="button" class="ok" id="qVal"></button><button type="button" id="qRaz">Effacer</button></span></div>
<p class="q-st" id="qSt"></p><div class="q-bilan" id="qBil" hidden></div><div class="q-grid" id="qGr"></div>
<p class="q-st">Questions et corrections établies par une IA d’après les annales{RAP} et les programmes recensés ; non officielles. Note d’une question : (bonnes cases cochées − mauvaises) / nombre de bonnes réponses, au moins 0.</p></main>
""".replace("{RAP}", self.rap.replace(", ", ", les "))
        self.poser("qcm.html", page(self.site, "qcm.html", "QCM d’entraînement — %s" % self.site["nom"], corps, "QCM d'entraînement corrigés.",
                   self.menu("qcm", ("↑ QCM", "index.html#qcm-entrainement", "")), "qcm",
                   scripts='<script src="donnees/qcm.js?v=%s"></script>\n<script src="js/commun.js?v=%s"></script>\n<script src="js/qcm.js?v=%s"></script>\n' % (v, v, v), pied=False))

    # ── labos ──
    def lire_labos(self):
        self.labos = []
        d = self.p.donnees / "labos"
        for f in sorted(d.glob("*.json")) if d.is_dir() else []:
            x = lire_json(f)
            x["id"] = f.stem
            x.setdefault("groupe", "Outils")
            if x.get("type") == "libre" and x.get("fichier"):
                x["html"] = lire_texte(d / x["fichier"])
            self.labos.append(x)
        self.labos.sort(key=lambda x: (x.get("ordre", 9), x["titre"]))

    def pages_labos(self):
        v = self.site["_v"]
        for x in self.labos:
            ch = self.adresse("labo:" + x["id"], "labo-%s.html" % slug(x["id"]))
            corps = '<main><div id="labo">%s</div></main>\n' % (x.get("html", "") if x.get("type") == "libre" else "")
            donnees = {k: val for k, val in x.items() if k not in ("html", "fichier")}
            scr = "<script>window.LABO=%s;</script>\n" % js(donnees) + ("" if x.get("type") == "libre" else '<script src="js/labos.js?v=%s"></script>\n' % v) + "<script>document.documentElement.classList.add('pret');</script>\n"
            self.poser(ch, page(self.site, ch, "%s — %s" % (x["titre"], self.site["nom"]), corps, x.get("description", ""),
                       self.menu("labo", ("↑ Outils", "index.html#outils", ""), [("Notions", "notions.html", "")] + ([("Annales", "annales.html", "")] if self.eps else [])),
                       "page", e(x["groupe"]), "<em>%s</em>" % e(x["titre"]), e(x.get("description", "")[:1].upper() + x.get("description", "")[1:]), scripts=scr))

    # ── accueil ──
    def accueil(self):
        s, t = self.site, self.t
        li = "".join('<li><span class="repere-retour" id="%s"></span><a href="%s">%s</a> — %s</li>' % (e(i["id"]), e(self.adresse("info:" + i["id"], i["id"] + ".html")), e(i["titre"]), e(i["desc"].rstrip(".") + ".")) for i in self.infos)
        for x in s.get("liens_accueil", []):
            li += '<li><a href="%s" target="_blank" rel="noopener">%s</a> — %s</li>' % (e(x["url"]), e(x["titre"]), e(x.get("desc", "")))
        if self.src:
            li += '<li><span class="repere-retour" id="sources"></span><a href="sources.html">Sources</a> — les sites d’où proviennent les documents recensés.</li>'
        cartes = []

        def carte(href, rep, titre, d, m=""):
            cartes.append('<a class="outil" href="%s"><span class="repere-retour" id="%s"></span><span class="outil-t">%s</span><span class="outil-d">%s</span>%s</a>' % (
                href, rep, titre, d, '<span class="outil-m">%s</span>' % m if m else ""))
        nom_d = "court" if len(s["domaines"]) > 6 and all(d.get("court") for d in s["domaines"]) else "nom"
        noms_t = [x["nom"].lower() for x in s["types_ressources"] if any(o["type"] == x["id"] for o in self.res)]
        carte("notions.html", "programme-par-notion", e(t["p1_nom"]), e((", ".join(noms_t)[:1].upper() + ", ".join(noms_t)[1:] if noms_t else "Programme officiel") + " — par notion du programme."),
              e(" · ".join(f.get("court") or f["nom"] for f in s["filieres"]) if len(s["filieres"]) > 1 else " · ".join(d[nom_d] for d in s["domaines"])))
        if self.eps:
            nat = {x["nature"] for L in self.docs.values() for x in L}
            carte("annales.html", "annales-des-concours", e(t["p2_nom"]), e(", ".join(n for k, n in (("enonce", "Énoncés"), ("corrige", "corrigés"), ("rapport", "rapports de jury"), ("video", "vidéos")) if k in nat) + "."),
                  e(" · ".join(b["nom"] for b in s["banques"] if any(o["banque"] == b["id"] for o in self.eps))))
        if self.conc:
            carte("chapitres/index.html", "annales-par-chapitre", 'Annales par chapitre <span class="outil-m">%d fiches</span>' % self.nb_chapitres, "Sujets %s par notion du programme." % self.t["sujets_de"])
        if getattr(self, "nb_sessions", 0):
            carte("epreuves/index.html", "annales-par-filiere", 'Annales par %sannée <span class="outil-m">%d sessions</span>' % (e(t["filiere"].lower()) + " et " if len(self.fil) > 1 else "", self.nb_sessions), "Sujets%s et corrigés%s, par année ou épreuve par épreuve." % (self.rap.replace(" de jury", ""), " des écrits" if self.ecr else ""))
        outils = ""
        if self.labos:
            gr = {}
            for x in self.labos:
                gr.setdefault(x["groupe"], []).append(x)
            outils = '<article class="cadre cadre-outils"><span class="repere-retour" id="outils"></span><h2>Outils interactifs</h2><div class="sous-cadres">%s</div></article>' % "".join(
                '<div class="sous-cadre-a"><h3>%s</h3><ul>%s</ul></div>' % (e(g), "".join('<li><a href="%s">%s</a>%s</li>' % (e(self.adresse("labo:" + x["id"], "")), e(x["titre"]), " — " + e(x["description"]) if x.get("description") else "") for x in L)) for g, L in gr.items())
        qcm = ""
        if self.qcm:
            qcm = '<aside class="cadre cadre-qcm large"><span class="repere-retour" id="qcm-entrainement"></span><h2>QCM d’entraînement</h2><p>Lots de questions sur les méthodes, les notions et les pièges des épreuves ; correction détaillée et renvois au programme.</p><ul>%s</ul></aside>' % "".join(
                '<li><strong>%s</strong> : %s</li>' % (e(x["nom"]), " · ".join('<a href="qcm.html?d=%s&amp;g=%d">%s</a>' % (e(x["d"]), i, e(g["g"])) for i, g in enumerate(x["g"]))) for x in self.qcm)
        corps = """<main style="max-width:none;padding:0;margin:0"><section class="accueil-cadres">
%s<aside class="cadre cadre-infos large"><h2>Informations</h2><ul>%s</ul></aside>
<article class="cadre cadre-plat%s"><h2>Plateformes</h2><p>%s</p><div class="outil-grid">%s</div></article>
%s
%s
</section></main>
""" % ('<h2 class="groupe-titre">%s</h2>\n' % e(t["groupe"]) if t["groupe"] else "", li, "" if outils else " large", e(t["plateformes_texte"]), "".join(cartes), outils, qcm)
        sur = t["accueil_surtitre"] or " · ".join([d[nom_d] for d in s["domaines"]] if len(s["domaines"]) < 13 else [f["nom"] for f in s["filieres"]] if len(s["filieres"]) > 2 else [d[nom_d] for d in s["domaines"][:10]] + ["…"])
        h1 = t["accueil_titre"] + (' <span class="h1-suite">%s</span>' % e(t["accueil_suite"]) if t["accueil_suite"] else "")
        pg = page(s, "index.html", "%s — %s" % (s["nom"], re.sub(r"<[^>]+>", "", t["accueil_titre"])), corps, t["accueil_texte"],
                  self.menu("index", None), "", e(sur), h1, e(t["accueil_texte"]))
        pg = pg.replace('<header class="hero">', '<header class="hero hero-accueil">', 1).replace("</header>", vignettes(s["domaines"]) + "</header>", 1)
        self.poser("index.html", pg)

    # ── tout ──
    def tout(self):
        if self.cote:
            affichage.relever(self.p, self.p.liens(), adresses(self.p))
        ver = hashlib.md5()
        for f in sorted((GABARITS / "js").glob("*.js")) + sorted((GABARITS / "css").glob("*.css")):
            ver.update(f.read_bytes())
        for f in sorted(self.p.donnees.rglob("*")):
            if f.is_file() and f.name != "adresses.json":
                ver.update(f.read_bytes())
        self.site["_v"] = ver.hexdigest()[:8]
        self.lire_infos()
        self.lire_qcm()
        self.lire_labos()
        self.donnees_js()
        self.pages_chapitres()
        self.pages_epreuves()
        self.pages_labos()
        self.pages_infos()
        self.page_sources()
        self.page_qcm()
        self.plateformes()
        self.accueil()
        ch = "404.html"
        self.poser(ch, page(self.site, ch, "Page introuvable — %s" % self.site["nom"], '<main><section class="ens-panel texte"><p>Cette adresse ne correspond à aucune page. Retour à l’<a href="index.html">index du site</a>.</p></section></main>', menu=self.menu("404"), h1="Page introuvable"))
        coul = "#c8401a"
        self.poser("favicon.svg", '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64"><rect width="64" height="64" rx="14" fill="%s"/><text x="32" y="45" font-family="Georgia,serif" font-size="38" font-weight="700" text-anchor="middle" fill="#fff">%s</text></svg>\n' % (coul, e(self.site["nom"][:1].upper())))
        for f in (GABARITS / "js").glob("*.js"):
            if f.name == "qcm.js" and not self.qcm or f.name == "labos.js" and not self.labos or f.name == "volet.js" and not self.cote:
                continue
            self.poser("js/" + f.name, f.read_text(encoding="utf-8"))
        self.poser("css/plateforme.css", (GABARITS / "css" / "plateforme.css").read_text(encoding="utf-8"))
        adr = (self.site.get("adresse") or "").rstrip("/")
        if adr:
            pages = sorted(p for p in self.faits if p.endswith(".html") and p != "404.html")
            self.poser("sitemap.xml", '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + "".join("<url><loc>%s/%s</loc></url>\n" % (e(adr), e("" if p == "index.html" else p)) for p in pages) + "</urlset>\n")
            self.poser("robots.txt", "User-agent: *\nAllow: /\nSitemap: %s/sitemap.xml\n" % adr)
        return self.ecrire_site()

    def ecrire_site(self):
        so = self.p.sortie
        so.mkdir(parents=True, exist_ok=True)
        ecrites = 0
        for ch, t in self.faits.items():
            f = so / ch
            if not f.exists() or f.read_text(encoding="utf-8") != t:
                ecrire(f, t)
                ecrites += 1
        # fichiers fixes fournis par l'utilisateur (images, PDF personnels) : projets/<nom>/fixe/
        fixe = self.p.dossier / "fixe"
        gardes = set(self.faits)
        if fixe.is_dir():
            for f in fixe.rglob("*"):
                if f.is_file():
                    r = f.relative_to(fixe).as_posix()
                    gardes.add(r)
                    (so / r).parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(f, so / r)
        perdues = []
        for f in list(so.rglob("*")):
            if f.is_file() and f.relative_to(so).as_posix() not in gardes:
                r = f.relative_to(so).as_posix()
                if r.endswith(".html"):
                    perdues.append(r)
                f.unlink()
        # une adresse n'entre au registre que le jour où sa page existe ; elle n'en sort plus
        self.adresses = {k: v for k, v in self.adresses.items() if v and (k in self.adresses_connues or v in gardes)}
        ecrire_json(self.p.donnees / "adresses.json", self.adresses)
        manquantes = sorted(v for v in self.adresses.values() if v not in gardes)
        taille = sum(f.stat().st_size for f in so.rglob("*") if f.is_file())
        return {"pages": sum(1 for p in gardes if p.endswith(".html")), "fichiers": len(gardes), "ecrites": ecrites, "octets": taille, "retirees": perdues, "manquantes": manquantes}
