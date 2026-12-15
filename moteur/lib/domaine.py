"""Premier écran du mode sans Claude : l'état des lieux du domaine, d'où découlent matières, concours et sites. Tout y est coché d'avance."""
import datetime
import re
import shutil
import threading
import time

from . import audit, programme
from .donnees import TABLES, VERROU, Erreur, ecrire, ecrire_json, lire_json, lire_texte, lire_tsv, slug
from .classer import sans_accents
from .explorer import Exploration
from .regles import hote, url_interdite

LIMITE = "Toute formation peut convenir — université, classe préparatoire, lycée, CAP, BEP, brevet, BTS, concours — pourvu que des annales et des cours ou exercices soient publiés en accès libre."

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


def nommees(cat, texte):
    """Les spécialités que l'utilisateur a nommées (« CAP boulanger »), quand le catalogue distingue matières communes et spécialités → ensemble d'identifiants à cocher, ou None : tout cocher"""
    communs = lire_json(cat[2] / "catalogue.json", {}).get("communs") if cat else None
    if not communs:
        return None
    t, out = " " + re.sub(r"[^a-z0-9]+", " ", sans_accents(texte)) + " ", set()
    for d in lire_json(cat[2] / "donnees" / "site.json", {}).get("domaines", []):
        if d["id"] not in communs and any(re.search(r" %ss? " % re.escape(m.replace("-", " ")), t) for m in d.get("reconnaitre", "").split()):
            out.add(d["id"])
    return out | set(communs) if out else None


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
            garde = nommees(cat, A.get("texte", ""))
            for d in lire_json(cat[2] / "donnees" / "site.json", {}).get("domaines", []):
                out.append((d["id"], d["nom"], garde is None or d["id"] in garde))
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
        cat = catalogue_de(A.get("texte", "") + " " + depart(self.p)[1])
        if cat and not self.site:      # les cadres d'annales que le catalogue remplit déjà
            garde = nommees(cat, A.get("texte", ""))      # « CAP boulanger » : pas les annales du ministère de la Mer
            pleins = {o["banque"] for o in (extraire(cat[2], garde)["epreuves"] if garde else lire_tsv(cat[2] / "donnees" / "epreuves.tsv", TABLES["epreuves"]))}
            for b in lire_json(cat[2] / "donnees" / "site.json", {}).get("banques", []):
                if b["id"] in pleins and sans_accents(b["nom"]) not in connus:
                    out.append((b["nom"], b.get("site", ""), "annales fournies", True))
                    connus.add(sans_accents(b["nom"]))
        for b in (self.site or {}).get("banques", []):
            if sans_accents(b["nom"]) not in connus:
                out.append((b["nom"], b.get("site", ""), "", True))
                connus.add(sans_accents(b["nom"]))
        out += [(x, "", "écrit dans le formulaire", True) for x in dits if sans_accents(x) not in connus]
        return out

    def sites_proposes(self, A, tri="equilibre"):
        L, vus = [], set()
        cat = catalogue_de(A.get("texte", "") + " " + depart(self.p)[1])
        garde = nommees(cat, A.get("texte", ""))
        utiles = {o["source"] for t in ("ressources", "documents") for o in extraire(cat[2], garde)[t]} if garde else None      # « CAP boulanger » : pas les sites de coiffure
        for o in self.sources_de(cat[2]) if cat else []:
            if utiles is not None and o["id"] not in utiles:
                continue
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
        autres = '<details%s><summary>%s</summary>%s</details>' % ("" if A["secteurs"] else " open", "Changer de discipline ou de diplôme" if A["secteurs"] else "Cocher la discipline ou le diplôme le plus proche", form(
            '<div class="o">%s</div>' % "".join('<label><input type="checkbox" name="sect" value="%s"%s> %s</label>' % (c, " checked" if c in A["secteurs"] else "", e(n)) for c, n in noms.items()), "Refaire l'état des lieux", "refaire"))
        if not A["secteurs"] and not catalogue_de(A.get("texte", "") + " " + depart(self.p)[1]):      # inconnu, mais pas impossible : l'utilisateur apporte matières et sites
            out = section("Domaine à préciser", "<p><b>« %s » ne figure pas parmi les %d disciplines et diplômes que l'outil connaît.</b> Deux façons de continuer :</p><ul><li>l'indiquer soi-même dessous : matières, examens, et surtout les <b>sites</b> qui publient cours, exercices ou annales ;</li><li>ou cocher la discipline ou le diplôme le plus proche, pour recevoir des propositions.</li></ul><p class=\"x\">%s</p>" % (e(A["texte"]), len(noms), LIMITE) + autres.replace(" open>", ">"))
        else:
            out = section("", (("<p>« %s » : %s — %s.</p>" % (e(court(A["texte"], 80)), "discipline reconnue" if any(c.isdigit() for c in A["secteurs"]) else "diplôme reconnu", compris)) if A["secteurs"] else "") + autres + ("<p class=\"x\">%s</p>" % e(A["erreur"]) if A.get("erreur") else ""))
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
        corps = '<label>Nom du site</label>%s' % texte("nom", (self.site or {}).get("nom") or (cat and not nommees(cat, A.get("texte", "")) and lire_json(cat[2] / "donnees" / "site.json", {}).get("nom")) or court(A["texte"], 50))
        corps += "<label>Matières <span class=\"x\">— %d proposées ; décocher celles qui ne conviennent pas</span></label><div class=\"o\">%s</div>%s" % (len(mat), "".join(case("mat", v, e(n), c) for v, n, c in mat), zone("mat_plus", "", "Autre matière, une par ligne (facultatif)").replace("<textarea", '<textarea style="min-height:2.6rem"'))
        corps += "<label>Examens, concours et débouchés <span class=\"x\">— %d connus ; ceux qui sont cochés auront un cadre d'annales</span></label><div class=\"o\">%s</div>%s" % (len(conc), "".join(case("conc", "%s|%s" % (n, u), "<span>%s%s</span>" % (e(n), ' <span class="x">%s</span>' % e(m) if m else ""), c) for n, u, m, c in conc), zone("conc_plus", "", "Autre examen ou concours : nom | adresse officielle en https (facultatif)").replace("<textarea", '<textarea style="min-height:2.6rem"'))
        base, siens = "?tri=", {hote(o["url"]) for o in self.p.table("sources")} if fait else None
        corps += '<label id="sites">Sites à explorer <span class="x">— %s</span></label>' % ("%d, du plus important au moins important ; décocher ceux qui ne conviennent pas" % len(sites) if sites else "aucun n'est connu pour ce domaine : les indiquer dans la case")
        if A["etablissements"]:
            corps += '<p class="x">Universités classées par : %s</p>' % " · ".join("<b>%s</b>" % e(n) if k == tri else '<a href="%s%s#sites">%s</a>' % (base, k, e(n.lower())) for k, n in TRIS)
        corps += zone("sites_plus", "", "Autre site, un par ligne : https://… (la page qui liste les cours, exercices ou annales)").replace("<textarea", '<textarea style="min-height:%srem"' % ("2.6" if sites else "5"))
        corps += "" if not sites else '<p class="x"><button type="button" class="s2" style="margin:0;padding:.2rem .7rem" onclick="var c=this.form.querySelectorAll(\'input[name=s]\'),v=[].some.call(c,function(x){return!x.checked});c.forEach(function(x){x.checked=v})">tout cocher, tout décocher</button></p><table><thead><tr><th>Rang</th><th>Site</th><th>Nature</th><th>Ce qui le place là</th></tr></thead><tbody>'
        for i, s in enumerate(sites, 1):
            c = s.get("chiffres") or {}
            quoi = " · ".join(x for x in ("%s étudiants" % milliers(c["etudiants"]) if c.get("etudiants") else "", "%s candidats pour %s places" % (milliers(c["candidats"]), milliers(c["places"])) if c.get("candidats") else "", "%d %% en emploi" % round(c["emploi"]) if c.get("emploi") else "") if x)
            corps += '<tr><td>%d</td><td><label style="margin:0;font-weight:600"><input type="checkbox" name="s" value="%s|%s|%s"%s> %s</label><a class="x" href="%s" target="_blank" rel="noopener">%s</a></td><td>%s</td><td class="x">%s</td></tr>' % (i, e(s["url"]), e(s["type"]), e(s["nom"].replace("|", " ")), " checked" if siens is None or hote(s["url"]) in siens else "", e(s["nom"]), e(s["url"]), e(hote(s["url"])), e(s["nature"]), e(quoi or ("choisi pour ses documents en accès libre" if s.get("ident") else "référence du domaine")))
        corps += "</tbody></table>" if sites else ""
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
                raise Erreur("Cocher au moins une discipline ou un diplôme.")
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
        plus = [(re.search(r"https?://\S+", x) or [x])[0] for x in lignes(q.get("sites_plus", ""))]
        for u in plus:
            if url_interdite(u):
                raise Erreur("%s : %s" % (u, url_interdite(u)))
        self.composer(A, mats, conc, q.get("nom", "").strip())
        self.page_etudes(A)
        # les sites, dans l'ordre affiché
        ancien, pris, L = {}, set(), []
        for o in self.p.table("sources"):
            ancien.setdefault((hote(o["url"]), o["type"] == "officiel", o["remarque"] if o["remarque"].startswith("concours : ") else ""), o)
        choisis = [(x.split("|", 2) + ["", "", ""])[:3] + [""] for x in q.multi("s")]
        choisis += [[u, "autre", hote(u), ""] for u in plus if not any(u == x[0] for x in choisis)]
        sites = list(choisis)
        # les pages d'annales officielles des concours cochés, en plus des sites choisis
        for o in audit.concours(A.get("secteurs", [])):
            if o["annales"] and any(sans_accents(c[0]) == sans_accents(o["nom"]) for c in conc):
                u = [y for y in o["annales"].split() if not any(y == x[0] and x[1] == "officiel" for x in sites)]
                for x in [x for x in choisis if x[0] in u]:      # même page dans les deux listes : lue comme page d'annales, sous le nom du site
                    choisis[choisis.index(x)] = [x[0], "officiel", x[2], o["nom"]]
                    u.remove(x[0])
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
        if not A.get("evolution") and not (audit.chiffres_publics(A.get("secteurs")) and audit.concours(A["secteurs"])) or f.exists() and "outil: oui" not in lire_texte(f)[:400]:
            return
        net = lambda t: str(t).replace("|", " ").replace("[", "(").replace("]", ")")
        bout = lambda u: ".".join(hote(u).split(".")[-2:])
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
            out += ["## Concours et métiers", "", "| Concours | Métier | Annales |", "|---|---|---|"] + ["| [%s](%s) | %s | %s |" % (net(o["nom"]), o["site"], net(o["metier"]), "[%s](%s)" % ("officielles" if bout(o["annales"].split()[0]) == bout(o["site"]) else "sur " + bout(o["annales"].split()[0]), o["annales"].split()[0]) if o["annales"] else "—") for o in sorted(C, key=lambda o: o["rang"])] + [""]
        f.parent.mkdir(exist_ok=True)
        f.write_text("\n".join(out), encoding="utf-8", newline="\n")

    def composer(self, A, mats, conc, nom):
        """Écrit site.json et les programmes d'après les cases cochées ; ce qui existe déjà est gardé."""
        from .assistant import depuis_catalogue
        cat = catalogue_de(A.get("texte", "") + " " + depart(self.p)[1])
        neuf = self.site is None
        if neuf and cat:
            depuis_catalogue(self.p, cat[0], True)
        avant_cat = set() if neuf else {d["id"] for d in self.site["domaines"]}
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
        # une filière dont toutes les matières sont décochées n'a plus lieu d'être ; celles du catalogue reviennent avec leurs matières
        if cat:
            s["filieres"] += [f for f in lire_json(cat[2] / "donnees" / "site.json", {}).get("filieres", []) if f["id"] not in {x["id"] for x in s["filieres"]} and any(f["id"] in d.get("filieres", []) for d in doms)]
        if all(d.get("filieres") for d in doms):
            s["filieres"] = [f for f in s["filieres"] if any(f["id"] in d["filieres"] for d in doms)]
            for f in s["filieres"]:
                if f.get("inclut"):
                    f["inclut"] = [i for i in f["inclut"] if i in {x["id"] for x in s["filieres"]}]
        fil = s["filieres"][0]["id"]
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
                for x in src:
                    if x.stem.split("--")[0] in {y["id"] for y in s["filieres"]}:
                        shutil.copy2(x, ici / x.name)
                if not list(ici.glob("*--%s.json" % d["id"])):
                    shutil.copy2(src[0], f)
                continue
            ch = programme.lire_plan("Cours, documents et entraînements", programme.prefixe(fil, d["id"]))
            ch[0]["titre"], ch[0]["mots"] = d["nom"], (voc.get(sans_accents(d["nom"]), "") + " " + wiki.get(d["nom"], "")).strip()
            ecrire_json(f, {"chapitres": ch})
        if cat:
            self.accorder(cat, s, avant_cat)
        with VERROU:      # les documents déjà proposés sont relus avec le nouveau programme
            self.p.changer_candidats({u: {"avis": ""} for u, x in self.p.candidats().items() if not x["etat"]})

    def accorder(self, cat, s, avant):
        """Les tableaux suivent les matières et les examens cochés : ce qui vise une matière absente est ôté, ce qui vise une matière du catalogue ajoutée après coup revient."""
        doms, bq = {d["id"] for d in s["domaines"]}, {b["id"] for b in s["banques"]}
        for d in (self.p.donnees / "programme").glob("*.json"):
            if d.stem.split("--")[-1] not in doms:
                d.unlink()
        neuves = doms - avant if avant else set()
        if neuves:
            for t, L in extraire(cat[2], neuves, bq).items():
                self.p.ajouter(t, L)
        garde = extraire(self.p.dossier, doms, bq)
        if any(len(L) < len(self.p.table(t)) for t, L in garde.items()):
            if avant:      # projet déjà commencé : une copie des données d'avant, par prudence
                shutil.rmtree(self.p.dossier / "donnees-precedentes", ignore_errors=True)
                shutil.copytree(self.p.donnees, self.p.dossier / "donnees-precedentes")
            for t, L in garde.items():
                self.p.ecrire_table(t, L)
        # analyses, QCM et outils d'une matière absente
        for dos, place in (("analyses", 1), ("qcm", 0)):
            for f in (self.p.donnees / dos).glob("*--*"):
                if f.stem.split("--")[place] not in doms:
                    f.unlink()
        eps = {o["id"] for o in self.p.table("epreuves")}
        for f in (self.p.donnees / "qcm").glob("*.txt"):      # une question reste, son renvoi à une épreuve absente non
            t = lire_texte(f)
            net = re.sub(r"(?m)^E:(.*)\n", lambda m: "".join("E: %s\n" % " ".join(L) for L in [[i for i in m[1].split() if i in eps]] if L), t if t.endswith("\n") else t + "\n")
            if net != t:
                ecrire(f, net)
        for f in (self.p.donnees / "labos").glob("*.json"):
            o = lire_json(f, {})
            if o.get("domaine", "") not in doms | {""}:
                f.unlink()
                continue
            sujets = [x for y in [o] + o.get("sections", []) for x in y.get("sujets", []) if "&e=" in x.get("lien", "") and x["lien"].split("&e=")[1].split("&")[0] not in eps]
            for x in sujets:
                del x["lien"]
            if sujets:
                ecrire_json(f, o)


def extraire(dossier, doms, banques=None):
    """Les lignes des tableaux d'un projet ou d'un catalogue qui concernent ces matières → {table: lignes}"""
    d = dossier / "donnees"
    ids = {i for f in (d / "programme").glob("*--*.json") if f.stem.split("--")[-1] in doms for c in lire_json(f, {}).get("chapitres", []) for i in [c["id"]] + [n["id"] for n in c.get("notions", [])]}
    T = {t: lire_tsv(d / (t + ".tsv"), TABLES[t]) if (d / (t + ".tsv")).exists() else [] for t in ("epreuves", "documents", "concordances", "ressources", "calendrier")}
    E = [dict(o, domaines=o["domaines"] if "*" in o["domaines"] else " ".join(x for x in o["domaines"].split() if x in doms)) for o in T["epreuves"] if banques is None or o["banque"] in banques]
    E = [o for o in E if o["domaines"]]
    eps = {o["id"] for o in E}
    R = [dict(o, cible=" ".join(x for x in o["cible"].split() if x in ids)) for o in T["ressources"]]
    return {"epreuves": E, "documents": [o for o in T["documents"] if o["epreuve"] in eps], "concordances": [o for o in T["concordances"] if o["epreuve"] in eps and o["chapitre"] in ids], "ressources": [o for o in R if o["cible"]],
            "calendrier": [o for o in T["calendrier"] if banques is None or not o["banque"] or o["banque"] in banques]}
