"""Premier écran du mode sans Claude : l'état des lieux du domaine, d'où découlent matières, concours et sites. Tout y est coché d'avance."""
import datetime
import re
import shutil
import threading
import time

from . import audit, programme
from .donnees import VERROU, Erreur, ecrire_json, lire_json, lire_texte, slug
from .classer import sans_accents
from .explorer import Exploration
from .regles import hote, url_interdite

LIMITE = "L'outil se limite aux études supérieures : il ne peut construire une plateforme que là où des universités, des classes préparatoires, des écoles ou des instituts publient en accès libre leurs cours, exercices, travaux dirigés, examens ou annales."

TRIS = [("equilibre", "Équilibre des trois critères"), ("etudiants", "Nombre d'étudiants"), ("candidats", "Candidatures en master"), ("emploi", "Emploi après le master")]


def depart(projet):
    """→ (domaines, concours) écrits par l'utilisateur dans le formulaire"""
    f = projet.dossier / "depart.txt"
    t = lire_texte(f) if f.exists() else ""
    d, b = (re.search(r"^domaines : (.*)$", t, re.M) or [None, ""])[1], (re.search(r"concours : (.*)$", t, re.M) or [None, ""])[1]
    return d.strip(), "" if b.strip() == "à proposer" else b.strip()


def milliers(n):
    return "{:,}".format(int(n)).replace(",", " ")


def court_de(nom):
    """Nom court d'une matière, pour les cadres étroits."""
    c = re.sub(r"^(Droit|Sciences?|Études?|Histoire|Littératures?|Langues?)( et [\w ]+?)? (de la |de l[’']|des |du |de |d[’'])", "", nom)
    c = c[:1].upper() + c[1:]
    c = c if len(c) >= 4 else nom
    if len(c) > 24:
        c = re.sub(r"( (et|de|des|du|la|le|les|en|à|l|d)|[ :,’'])+$", "", c.split(" : ")[0][:25].rpartition(" ")[0] if len(c.split(" : ")[0]) > 24 else c.split(" : ")[0])
    return c


def catalogue_de(texte):
    """Le catalogue fourni avec l'outil qui correspond au domaine, s'il y en a un → (identifiant, nom, dossier) ou None"""
    from .assistant import catalogues
    t = " " + re.sub(r"[^a-z0-9]+", " ", sans_accents(texte)) + " "
    meilleur, nb = None, (0, 0)
    for k, n, d, _ in catalogues():      # « prépa ECT, économie et droit » : plusieurs peuvent convenir, on garde celui qui a le plus de mots en commun
        mots = lire_json(d / "catalogue.json", {}).get("reconnaitre", "").split()
        lieux = [(t.find(" %s " % m.replace("-", " ")), len(m.split("-"))) for m in mots]
        v = (sum(n for i, n in lieux if i >= 0), -min([i for i, _ in lieux if i >= 0], default=0))      # à égalité, le premier mot écrit l'emporte
        if v[0] and (not meilleur or v > nb):
            meilleur, nb = (k, n, d), v
    return meilleur


class EcranDomaine:
    def audit(self):
        return lire_json(self.p.dossier / "etat-des-lieux.json", {})

    def lancer_audit(self, secteurs=None):
        from .assistant import TRAVAUX
        cle = (self.p.nom, "domaine")
        if TRAVAUX.get(cle) and not TRAVAUX[cle]["fini"]:
            return
        t = TRAVAUX[cle] = {"fini": False, "debut": time.time(), "etape": "Reconnaissance du domaine"}
        p = self.p

        def go():
            try:
                dom, ban = depart(p)
                texte = dom or (p.site()["nom"] if (p.donnees / "site.json").exists() else p.nom)
                A = audit.faire(texte + " " + ban if not audit.reconnaitre(texte) else texte, secteurs, lambda x: t.update(etape=x))
                A["texte"] = texte
                ecrire_json(p.dossier / "etat-des-lieux.json", A)
            except Exception as err:      # jamais bloquant : on continue sans les chiffres
                ecrire_json(p.dossier / "etat-des-lieux.json", {"le": datetime.date.today().isoformat(), "texte": depart(p)[0] or p.nom, "secteurs": secteurs or [], "possibles": [], "etablissements": [], "formations": [], "erreur": "%s : %s" % (type(err).__name__, err)})
            finally:
                t["fini"] = True
        threading.Thread(target=go, daemon=True).start()

    # ── ce que l'outil propose ──
    def matieres_proposees(self, A):
        """→ [(valeur, nom, coché)] ; valeur = identifiant du catalogue ou nom"""
        cat, out, vus = catalogue_de(A.get("texte", "") + " " + depart(self.p)[1]), [], set()
        if cat:
            for d in lire_json(cat[2] / "donnees" / "site.json", {}).get("domaines", []):
                out.append((d["id"], d["nom"], True))
                vus.add(sans_accents(d["nom"]))
        for d in (self.site or {}).get("domaines", []):
            if sans_accents(d["nom"]) not in vus and not any(v == d["id"] for v, _, _ in out):
                out.append((d["id"], d["nom"], True))
                vus.add(sans_accents(d["nom"]))
        if not cat and not self.site:
            dits = [x.strip() for x in re.split(r"[;,\n]| et | / ", depart(self.p)[0]) if len(x.strip()) > 3]
            L = audit.matieres(A.get("secteurs", []))
            # « Musique » parmi les arts, « Anglais » parmi les langues : on ne coche que ce qui y ressemble
            dit = {m[:6] for m in re.findall(r"[a-z]{4,}", sans_accents(depart(self.p)[0]))}
            vise = [n for n, m, c in L if c in ("21", "23") and dit & {x[:6] for x in re.findall(r"[a-z]{4,}", sans_accents(n + " " + m))}]
            for nom, _, code in L:
                if sans_accents(nom) not in vus:
                    vus.add(sans_accents(nom))
                    out.append((nom, nom, not vise or code not in ("21", "23") or nom in vise or nom.startswith("Méthode")))
            if L:      # une matière écrite par l'utilisateur et que la liste n'a pas
                connus = " ".join(vus) + " " + " ".join(o["mots"] for o in audit.disciplines() if o["code"] in A["secteurs"])
                dits = [x for x in dits if not any(m[:5] in connus for m in re.findall(r"[a-z]{5,}", sans_accents(x)))]
            if L and dits or not L and (len(dits) > 1 or not A.get("formations")):
                for x in dits:
                    nom = re.sub(r"\(.*?\)", "", x).strip().capitalize() if x.islower() else re.sub(r"\(.*?\)", "", x).strip()
                    if nom and sans_accents(nom) not in vus:
                        out.append((nom, nom, True))
                        vus.add(sans_accents(nom))
            for i, f in enumerate([] if L else A.get("formations", [])[:24]):
                if sans_accents(f["nom"]) not in vus:
                    vus.add(sans_accents(f["nom"]))
                    out.append((f["nom"], f["nom"], i < 12 and len(dits) < 2))
        return out

    def concours_proposes(self, A):
        """→ [(nom, adresse, métier, coché)]"""
        dits = [x.strip() for x in re.split(r"[;,\n]", depart(self.p)[1]) if x.strip()]
        plat, out = sans_accents(" ".join(dits)), []
        rendus = {sans_accents(b["nom"]) for b in (self.site or {}).get("banques", [])}
        prepa = bool(re.search(r"(?<![a-z])(prepas?|cpge|khagne|ecg|ect)(?![a-z])", sans_accents(A.get("texte", "") + " " + plat)))      # en classe préparatoire, les concours sont connus : les autres sont proposés sans être cochés
        for o in sorted(audit.concours(A.get("secteurs", [])), key=lambda o: o["rang"]):
            mots = [sans_accents(o["nom"])] + [m.replace("-", " ") for m in o["mots"].split()]
            dit = any(re.search(r"(?<![a-z])%s" % re.escape(m), plat) for m in mots if len(m) > 2)
            out.append((o["nom"], o["site"], o["metier"], dit or o["rang"] == "1" and not (prepa and plat) or sans_accents(o["nom"]) in rendus))
            if dit:
                dits = [x for x in dits if not any(re.search(r"(?<![a-z])%s" % re.escape(m), sans_accents(x)) for m in mots if len(m) > 2)]
        connus = {sans_accents(x[0]) for x in out}
        for b in (self.site or {}).get("banques", []):
            if sans_accents(b["nom"]) not in connus:
                out.append((b["nom"], b.get("site", ""), "", True))
                connus.add(sans_accents(b["nom"]))
        out += [(x, "", "écrit dans le formulaire", True) for x in dits if sans_accents(x) not in connus]
        return out

    def sites_proposes(self, A, tri="equilibre"):
        L, vus = [], set()
        cat = catalogue_de(A.get("texte", "") + " " + depart(self.p)[1])
        for o in self.sources_de(cat[2]) if cat else []:
            h = hote(o["url"])
            if h not in vus:
                vus.add(h)
                L.append(dict(o, note={"officiel": 78, "universite": 80, "professeur": 70, "video": 60}.get(o["type"], 65)))
        return audit.sites(A, L, tri, siens=self.p.table("sources"))

    # ── l'écran ──
    def get_domaine(self, q):
        from .assistant import TRAVAUX, choix, court, e, form, section, texte, zone
        A, t = self.audit(), TRAVAUX.get((self.p.nom, "domaine"))
        if t and not t["fini"]:
            return section("L'outil dresse l'état des lieux — %d s" % (time.time() - t["debut"]), "<p>%s…</p><p class=\"x\">Étudiants, formations, établissements, concours, sites : une vingtaine de secondes.</p>" % e(t["etape"]))
        if not A:
            self.lancer_audit()
            return section("L'outil dresse l'état des lieux", "<p>Étudiants, formations, établissements, concours, sites : une vingtaine de secondes.</p>")
        noms = {o["code"]: o["nom"] for o in audit.disciplines()}
        compris = ", ".join("<b>%s</b>" % e(noms.get(c, c)) for c in A["secteurs"])
        autres = '<details%s><summary>%s</summary>%s</details>' % ("" if A["secteurs"] else " open", "Changer de discipline" if A["secteurs"] else "Cocher la ou les disciplines les plus proches", form(
            '<div class="o">%s</div>' % "".join('<label><input type="checkbox" name="sect" value="%s"%s> %s</label>' % (c, " checked" if c in A["secteurs"] else "", e(n)) for c, n in noms.items()), "Refaire l'état des lieux", "refaire"))
        if not A["secteurs"] and not catalogue_de(A.get("texte", "") + " " + depart(self.p)[1]):
            return section("Domaine non reconnu", "<p><b>« %s » ne correspond à aucune des %d disciplines de l'enseignement supérieur que l'outil connaît.</b></p><p>%s</p><p>Cocher la ou les disciplines les plus proches, ou <a href=\"/\">choisir un autre domaine</a>.</p>" % (e(A["texte"]), len(noms), LIMITE) + form(
                '<div class="o">%s</div>' % "".join('<label><input type="checkbox" name="sect" value="%s"> %s</label>' % (c, e(n)) for c, n in noms.items()), "Continuer avec cette discipline", "refaire"), "err")
        out = section("", (("<p>« %s » : discipline reconnue — %s.</p>" % (e(court(A["texte"], 80)), compris)) if A["secteurs"] else "") + autres + ("<p class=\"x\">%s</p>" % e(A["erreur"]) if A.get("erreur") else ""))
        if A.get("evolution"):
            out += self.chiffres(A)
        # ── le formulaire unique ──
        tri = q.get("tri") if q.get("tri") in dict(TRIS) else "equilibre"
        mat, conc, sites = self.matieres_proposees(A), self.concours_proposes(A), self.sites_proposes(A, tri)
        cat, fait = catalogue_de(A.get("texte", "") + " " + depart(self.p)[1]), bool(self.site and self.p.etat().get("lieux_valides"))
        if fait:      # déjà validé une fois : on rend les cases comme l'utilisateur les a laissées
            mat = [(v, n, v in {d["id"] for d in self.site["domaines"]}) for v, n, _ in mat]
            conc = [(n, u, m, sans_accents(n) in {sans_accents(b["nom"]) for b in self.site["banques"]}) for n, u, m, _ in conc]
        case = lambda nom, v, lib, coche: '<label><input type="checkbox" name="%s" value="%s"%s> %s</label>' % (nom, e(v), " checked" if coche else "", lib)
        corps = '<label>Nom du site</label>%s' % texte("nom", (self.site or {}).get("nom") or (cat and lire_json(cat[2] / "donnees" / "site.json", {}).get("nom")) or court(A["texte"], 50))
        corps += "<label>Matières <span class=\"x\">— %d proposées ; décocher celles qui ne conviennent pas</span></label><div class=\"o\">%s</div>%s" % (len(mat), "".join(case("mat", v, e(n), c) for v, n, c in mat), zone("mat_plus", "", "Autre matière, une par ligne (facultatif)").replace("<textarea", '<textarea style="min-height:2.6rem"'))
        corps += "<label>Concours et débouchés <span class=\"x\">— %d connus ; ceux qui sont cochés auront un cadre d'annales</span></label><div class=\"o\">%s</div>%s" % (len(conc), "".join(case("conc", "%s|%s" % (n, u), "<span>%s%s</span>" % (e(n), ' <span class="x">%s</span>' % e(m) if m else ""), c) for n, u, m, c in conc), zone("conc_plus", "", "Autre concours : nom | adresse officielle en https (facultatif)").replace("<textarea", '<textarea style="min-height:2.6rem"'))
        base, siens = "?tri=", {hote(o["url"]) for o in self.p.table("sources")} if fait else None
        corps += '<label id="sites">Sites à explorer <span class="x">— %d, du plus important au moins important ; décocher ceux qui ne conviennent pas</span></label><p class="x">Universités classées par : %s</p>' % (len(sites), " · ".join("<b>%s</b>" % e(n) if k == tri else '<a href="%s%s#sites">%s</a>' % (base, k, e(n.lower())) for k, n in TRIS))
        corps += '<p class="x"><button type="button" class="s2" style="margin:0;padding:.2rem .7rem" onclick="var c=this.form.querySelectorAll(\'input[name=s]\'),v=[].some.call(c,function(x){return!x.checked});c.forEach(function(x){x.checked=v})">tout cocher, tout décocher</button></p><table><thead><tr><th>Rang</th><th>Site</th><th>Nature</th><th>Ce qui le place là</th></tr></thead><tbody>'
        for i, s in enumerate(sites, 1):
            c = s.get("chiffres") or {}
            quoi = " · ".join(x for x in ("%s étudiants" % milliers(c["etudiants"]) if c.get("etudiants") else "", "%s candidats pour %s places" % (milliers(c["candidats"]), milliers(c["places"])) if c.get("candidats") else "", "%d %% en emploi" % round(c["emploi"]) if c.get("emploi") else "") if x)
            corps += '<tr><td>%d</td><td><label style="margin:0;font-weight:600"><input type="checkbox" name="s" value="%s|%s|%s"%s> %s</label><a class="x" href="%s" target="_blank" rel="noopener">%s</a></td><td>%s</td><td class="x">%s</td></tr>' % (i, e(s["url"]), e(s["type"]), e(s["nom"].replace("|", " ")), " checked" if siens is None or hote(s["url"]) in siens else "", e(s["nom"]), e(s["url"]), e(hote(s["url"])), e(s["nature"]), e(quoi or ("choisi pour ses documents en accès libre" if s.get("ident") else "référence du domaine")))
        corps += "</tbody></table>"
        plus = [o["nom"] for o in audit.concours(A.get("secteurs", [])) if o["annales"]]
        if plus:
            corps += '<p class="x">S\'y ajoutent d\'eux-mêmes les sites d\'annales officielles des concours cochés (connus pour : %s).</p>' % e(", ".join(plus))
        n = len(sites)
        corps += '<label>Profondeur de la recherche</label>' + choix("limite", [("15", "15 pages par site — rapide (3 min)"), ("30", "30 pages par site — normale (6 à 8 min)"), ("80", "80 pages par site — approfondie (20 min)")], "30")
        return out + section("Ce que je vous propose", "<p>Tout est coché d'avance. Après ce bouton, l'outil cherche et trie seul ; il ne posera de questions que sur les documents qu'il ne sait pas ranger.</p>" + form(corps, "Valider, chercher et trier", "valider", '<button class="s2" name="action" value="garder">Enregistrer sans chercher</button>'))

    def chiffres(self, A):
        from .assistant import e, section
        ev, an = A["evolution"], int(A["annee"])
        n = ev[-1][1]
        d = 100 * (n - ev[0][1]) / ev[0][1] if ev[0][1] else 0
        cur = A.get("cursus", {})
        nom = {"1er cycle": "licence (1er cycle)", "2ème cycle": "master (2e cycle)", "3ème cycle": "doctorat (3e cycle)"}
        out = "<table><tbody><tr><td>Étudiants à l'université, %d-%02d</td><td><b>%s</b> (%+.0f %% en %d ans)</td></tr>" % (an - 1, an % 100, milliers(n), d, len(ev) - 1)
        out += "<tr><td>Répartition</td><td>%s</td></tr>" % e(" · ".join("%s %s" % (milliers(v), nom.get(k, k.lower())) for k, v in cur.items() if v))
        out += "<tr><td>Établissements publics</td><td><b>%d</b></td></tr>" % len([x for x in A["etablissements"] if x.get("etudiants")])
        if A["formations"]:
            out += "<tr><td>Masters %s</td><td><b>%d</b> mentions, %s places, %s candidatures</td></tr>" % (e(A.get("session", "")), len(A["formations"]), milliers(sum(f["places"] for f in A["formations"])), milliers(sum(f["candidats"] for f in A["formations"])))
        out += "</tbody></table>"
        if A["formations"]:
            out += "<details><summary>Formations les plus demandées</summary><table><thead><tr><th>Mention de master</th><th>Candidatures</th><th>Places</th></tr></thead><tbody>%s</tbody></table></details>" % "".join("<tr><td>%s</td><td>%s</td><td>%s</td></tr>" % (e(f["nom"]), milliers(f["candidats"]), milliers(f["places"])) for f in sorted(A["formations"], key=lambda f: -f["candidats"])[:20])
        if A["etablissements"]:
            out += "<details><summary>Établissements, par importance</summary><table><thead><tr><th>Établissement</th><th>Étudiants</th><th>Candidatures</th><th>Places</th><th>Emploi</th><th>Note</th></tr></thead><tbody>%s</tbody></table><p class=\"x\">Note sur 100 : étudiants de la discipline (45 %%), candidatures en master (45 %%), emploi salarié 30 mois après le master (10 %%, car il ignore les professions libérales).</p></details>" % "".join(
                "<tr><td>%s</td><td>%s</td><td>%s</td><td>%s</td><td>%s</td><td>%d</td></tr>" % (e(x["nom"]), milliers(x["etudiants"]), milliers(x.get("candidats", 0)), milliers(x.get("places", 0)), "%d %%" % round(x["emploi"]) if x.get("emploi") else "—", round(x["note"])) for x in A["etablissements"][:30])
        return section("Le domaine en chiffres", out + '<p class="x">Source : %s, données ouvertes du ministère. L\'outil n\'y envoie que le numéro de la discipline.</p>' % audit.SOURCE)

    # ── validation ──
    def post_domaine(self, q):
        from .assistant import TRAVAUX, cases, lignes
        if q["action"] == "refaire":
            if not q.multi("sect"):
                raise Erreur("Cocher au moins une discipline.")
            (self.p.dossier / "etat-des-lieux.json").unlink(missing_ok=True)
            self.lancer_audit(q.multi("sect") or None)
            return "domaine", ""
        A = self.audit()
        mats = list(dict.fromkeys(q.multi("mat") + lignes(q.get("mat_plus", ""))))
        if not mats:
            raise Erreur("Garder au moins une matière.")
        conc = [cases(x) + [""] for x in q.multi("conc") + lignes(q.get("conc_plus", ""))]
        for c in conc:
            if c[1] and url_interdite(c[1]):
                raise Erreur("%s : %s" % (c[0], url_interdite(c[1])))
        self.composer(A, mats, conc, q.get("nom", "").strip())
        self.page_etudes(A)
        # les sites, dans l'ordre affiché
        ancien, pris, L = {}, set(), []
        for o in self.p.table("sources"):
            ancien.setdefault((hote(o["url"]), o["type"] == "officiel", o["remarque"] if o["remarque"].startswith("concours : ") else ""), o)
        choisis = [(x.split("|", 2) + ["", "", ""])[:3] + [""] for x in q.multi("s")]
        sites = list(choisis)
        # les pages d'annales officielles des concours cochés, en plus des sites choisis
        for o in audit.concours(A.get("secteurs", [])):
            if o["annales"] and any(sans_accents(c[0]) == sans_accents(o["nom"]) for c in conc):
                u = [y for y in o["annales"].split() if not any(y == x[0] for x in sites)]
                if u:
                    choisis.append([u[0], "officiel", o["nom"] + " — annales", o["nom"]] + u[1:])
        for u, typ, nom, concours, *suite in choisis:
            h = hote(u)
            rq = "concours : " + concours if concours else ""
            if (h, typ == "officiel", rq) not in ancien and (h, typ != "officiel", rq) in ancien and not concours:
                typ = "autre" if typ == "officiel" else "officiel"
            o = ancien.pop((h, typ == "officiel", rq), None) or {"id": "", "nom": nom, "url": u, "type": typ, "hotes": " ".join(dict.fromkeys([h] + [hote(y) for y in suite] + audit.hotes(u))), "contact": "", "veille": " ".join(suite), "remarque": rq}
            if concours:      # le catalogue a pu changer depuis
                o.update(veille=" ".join(suite), hotes=" ".join(dict.fromkeys(o["hotes"].split() + [hote(y) for y in suite])))
            if not o["id"]:
                base = i = slug(h.split(".")[-2] if h.count(".") else h, 14)
                n = 1
                while i in pris or any(y["id"] == i for y in ancien.values()):
                    n += 1
                    i = "%s%d" % (base, n)
                o["id"] = i
            pris.add(o["id"])
            L.append(o)
            if concours:
                self.annales_isolees(concours, o["id"])
        utiles = {o["source"] for t in ("ressources", "documents") for o in self.p.table(t)}
        L += [o for o in ancien.values() if o["id"] in utiles]      # un site déjà utilisé n'est jamais ôté
        self.p.ecrire_table("sources", L)
        self.site = self.p.site()
        et = self.p.etat()
        et["lieux_valides"] = True
        self.p.ecrire_etat(et)
        if q["action"] == "garder" or not L:
            return "sites", "%d matières, %d concours, %d sites enregistrés." % (len(self.site["domaines"]), len(self.site["banques"]), len(L))
        cle = (self.p.nom, "recherche")
        if cle in TRAVAUX and not TRAVAUX[cle].fini:
            return "recherche", "Une recherche est déjà en cours."
        TRAVAUX[cle] = Exploration(self.p, None, int(q.get("limite") or 30), trier=True).lancer()
        return "recherche", ""

    def annales_isolees(self, concours, source):
        """Les documents officiels que le catalogue connaît pour ce concours entrent dans la liste à trier."""
        L = audit.annales(concours)
        b = next((x["id"] for x in self.p.site()["banques"] if sans_accents(x["nom"]) == sans_accents(concours)), "")
        C = self.p.candidats()
        neufs = {o["url"]: {"titre": o["titre"], "lien": "", "texte": "", "source": source, "genre": "annale", "doc": "pdf", "pages": 0, "notes": [], "type": "", "nature": o["nature"], "annee": o["annee"], "banque": b, "etat": "", "ouvert": False, "le": ""}
                 for o in L if o["url"] not in C}
        if neufs and b:
            C.update(neufs)
            self.p.ecrire_candidats(C)

    def page_etudes(self, A):
        """Page « Études et débouchés » du site, écrite d'office d'après l'état des lieux ; elle se corrige ou se retire à l'écran Informations."""
        f = self.p.donnees / "infos" / "etudes.md"
        if not A.get("evolution") and not audit.concours(A.get("secteurs", [])) or f.exists() and "outil: oui" not in lire_texte(f)[:400]:
            return
        net = lambda t: str(t).replace("|", " ").replace("[", "(").replace("]", ")")
        out = ["titre: Études et débouchés", "desc: effectifs, formations, universités et concours du domaine", "menu: Études", "ordre: 3", "outil: oui", ""]
        if A.get("evolution"):
            ev, an = A["evolution"], int(A["annee"])
            out += ["## Le domaine en chiffres", "", "| Repère | Valeur |", "|---|---|", "| Étudiants à l'université, %d-%02d | %s |" % (an - 1, an % 100, milliers(ev[-1][1]))]
            out += ["| %s | %s |" % ({"1er cycle": "dont licence", "2ème cycle": "dont master", "3ème cycle": "dont doctorat"}.get(k, net(k)), milliers(v)) for k, v in A.get("cursus", {}).items() if v]
            out += ["", "Source : [données ouvertes du ministère de l'Enseignement supérieur](https://%s/)." % audit.SOURCE, ""]
        if A.get("formations"):
            out += ["## Masters les plus demandés", "", "| Mention | Candidatures | Places |", "|---|---|---|"] + ["| %s | %s | %s |" % (net(x["nom"]), milliers(x["candidats"]), milliers(x["places"])) for x in sorted(A["formations"], key=lambda x: -x["candidats"])[:15]] + [""]
        L = [x for x in A.get("etablissements", []) if x.get("etudiants")][:25]
        if L:
            out += ["## Universités, par importance", "", "Classées par nombre d'étudiants du domaine, candidatures en master et emploi après le master.", "", "| Université | Étudiants | Candidatures en master | Emploi salarié |", "|---|---|---|---|"]
            out += ["| %s | %s | %s | %s |" % ("[%s](%s)" % (net(x["nom"]), x["url"]) if (x.get("url") or "").startswith("https://") else net(x["nom"]), milliers(x["etudiants"]), milliers(x["candidats"]) if x.get("candidats") else "—", "%d %%" % round(x["emploi"]) if x.get("emploi") else "—") for x in L] + [""]
        C = audit.concours(A.get("secteurs", []))
        if C:
            out += ["## Concours et métiers", "", "| Concours | Métier | Annales |", "|---|---|---|"] + ["| [%s](%s) | %s | %s |" % (net(o["nom"]), o["site"], net(o["metier"]), "[officielles](%s)" % o["annales"].split()[0] if o["annales"] else "—") for o in sorted(C, key=lambda o: o["rang"])] + [""]
        f.parent.mkdir(exist_ok=True)
        f.write_text("\n".join(out), encoding="utf-8", newline="\n")

    def composer(self, A, mats, conc, nom):
        """Écrit site.json et les programmes d'après les cases cochées ; ce qui existe déjà est gardé."""
        from .assistant import depuis_catalogue
        cat = catalogue_de(A.get("texte", "") + " " + depart(self.p)[1])
        neuf = self.site is None
        if neuf and cat:
            depuis_catalogue(self.p, cat[0], True)
        s = lire_json(self.p.donnees / "site.json", None) or {
            "nom": nom or A.get("texte") or self.p.nom, "textes": {}, "polices": "google", "filieres": [{"id": "TOUS", "nom": "Toutes les années"}], "filiere_annales": "TOUS", "domaines": [], "banques": [],
            "types_ressources": [{"id": "cours", "nom": "Cours", "couleur": "accent"}, {"id": "fiche", "nom": "Fiches", "couleur": "green"}, {"id": "exo", "nom": "Exercices et entraînements", "court": "Exercices", "couleur": "petrole"}, {"id": "article", "nom": "Articles et études", "court": "Articles", "couleur": "gold"}]}
        if nom:
            s["nom"] = nom
        fil = s["filieres"][0]["id"]
        dcat = {d["id"]: d for d in lire_json(cat[2] / "donnees" / "site.json", {}).get("domaines", [])} if cat else {}
        avant = {d["id"]: d for d in s["domaines"]}
        par_nom = {sans_accents(d["nom"]): d for d in s["domaines"]}
        doms, pris = [], set()
        for m in mats:
            d = dcat.get(m) or avant.get(m) or par_nom.get(sans_accents(m))
            if not d:
                i = re.sub(r"[^A-Za-z0-9]", "", sans_accents(court_de(m)))[:10].upper() or "M"
                d = {"id": i, "nom": m[:1].upper() + m[1:], "court": court_de(m[:1].upper() + m[1:])}
            d = dict(d)
            base, n = d["id"], 1
            while d["id"] in pris:
                n += 1
                d["id"] = "%s%d" % (base, n)
            pris.add(d["id"])
            doms.append(d)
        # une matière décochée qui a déjà des liens n'est pas supprimée
        s["domaines"] = doms
        bq, noms = {sans_accents(b["nom"]): b for b in s.get("banques", [])}, set()
        s["banques"] = []
        for c in conc:
            k = sans_accents(c[0])
            if not c[0] or k in noms:
                continue
            noms.add(k)
            b = dict(bq.get(k) or {"id": re.sub(r"[^A-Za-z0-9]", "", sans_accents(c[0]))[:14].upper() or "B", "nom": c[0], "officiel": True})
            while any(x["id"] == b["id"] for x in s["banques"]):
                b["id"] += "2"
            if c[1] and not b.get("site"):
                b["site"] = c[1]
            s["banques"].append(b)
        if s.get("filiere_annales") not in {f["id"] for f in s["filieres"]}:
            s["filiere_annales"] = s["filieres"][-1]["id"]
        ecrire_json(self.p.donnees / "site.json", s)
        # programmes : ceux du catalogue, sinon un chapitre unique par matière, à détailler si l'on veut
        ici = self.p.donnees / "programme"
        ici.mkdir(exist_ok=True)
        voc = {sans_accents(n): m for n, m, _ in audit.matieres(A.get("secteurs", []))}
        if not voc and any(not list(ici.glob("*--%s.json" % d["id"])) and d["id"] not in dcat for d in doms):
            try:
                voc = audit.vocabulaire(A.get("secteurs", []), A.get("session", ""))
            except Erreur:
                pass
        sans = [d["nom"] for d in doms if not list(ici.glob("*--%s.json" % d["id"])) and not (cat and list((cat[2] / "donnees" / "programme").glob("*--%s.json" % d["id"])))]
        sans = [x for x in sans if not voc.get(sans_accents(x))]      # matières absentes des listes : leurs mots viennent de Wikipédia
        wiki = audit.lexique(sans) if sans else {}
        for d in doms:
            if list(ici.glob("*--%s.json" % d["id"])):
                continue
            f = ici / ("%s--%s.json" % (fil, d["id"]))
            src = sorted((cat[2] / "donnees" / "programme").glob("*--%s.json" % d["id"])) if cat else []
            if src:
                shutil.copy2(src[0], f)
                continue
            ch = programme.lire_plan("Cours, documents et entraînements", programme.prefixe(fil, d["id"]))
            ch[0]["titre"], ch[0]["mots"] = d["nom"], (voc.get(sans_accents(d["nom"]), "") + " " + wiki.get(d["nom"], "")).strip()
            ecrire_json(f, {"chapitres": ch})
        with VERROU:      # les documents déjà proposés sont relus avec le nouveau programme
            self.p.changer_candidats({u: {"avis": ""} for u, x in self.p.candidats().items() if not x["etat"]})
