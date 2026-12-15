"""Explorer les sites retenus et y relever les documents qui ressemblent au programme. Sans intelligence artificielle.

Politesse : robots.txt est respecté, une page à la fois par site, plus d'une seconde entre deux pages, un nombre de pages limité.
Les documents sont lus pour être classés, jamais copiés dans le site.
"""
import collections
import concurrent.futures as cf
import datetime
import html
import re
import threading
import time
import unicodedata
import urllib.parse
import urllib.robotparser

from .classer import Classeur, Matieres, annee_devinee, mots, nature_devinee, sans_accents, type_devine
from .donnees import VERROU, lire_json
from .lire import decoder, force, menage, page_html, pages_pdf, telecharger
from .liens import ouvrir, ouvrir_curl
from .regles import hote, normaliser, url_interdite
from .tri import ADMIN_DOC, PRESENTATION_URL, presentation

PAUSE = 1.2
NOM_ROBOT = "constructeur-plateforme"
IGNORER = re.compile(r"\.(jpe?g|png|gif|svg|webp|css|js|xml|rss|ico|mp[34]|zip|docx?|xlsx?|pptx?|odt|ods)(\?|$)|/(wp-json|feed|tag|tags|author|auteur|panier|cart|login|contact|recherche|search|rss|mentions?-legales|plan-du-site|politique|cookies|newsletter|agenda|boutique|print)\b|[?&](replytocom|share|sort|order|lang|print)=|/(en|es|de|it)/", re.I)


ACTUALITE = re.compile(r"/(actualites?|news(-?room)?|communiques?|presse|press|evenements?|events?|alumni|recrutement|emplois?|partenaires|admissions?|inscriptions?|qui-sommes-nous|a-propos|equipe|livre-d-or|abonnement|offres?|podcasts?-de-presse)(/|$|-)|\b(CP|communique|presse|inscriptions?)[-_ ]", re.I)
ANNALES = re.compile(r"annale|sujet|rapport|jury|corrig|copies?\b|epreuve|épreuve", re.I)
ANNALE_SURE = re.compile(r"annale|sujet|jury|corrig|copies?\b|enonce")
PAGE_ANNALES = re.compile(r"annale|sujet|jury|copies|examen|concours|epreuve|session")
LISTES = re.compile(r"/(categor(y|ies?)|themes?|tags?|mots?-cles?|rubriques?|archives?)/|/comment-page-", re.I)      # pages suivies, jamais proposées
ADMIN = re.compile(r"\badmis|\barrete\b|descriptif|mode (de )?(depot|operatoire)|infos? pratiques?|contenu |perfectionnement|retours? actualis|certificat de|plan (d.acces|(de |d.)?cite)|\bcpt\b|\braep\b|\bfir\b|temoignage|replay|notice|admissib|convocation|planning|calendrier|liste (princip|compl)|amendement|resolution(?! (de )?cas)|motion|plaquette|brochure|cadrage|reglement|guide|usuels|candidats?\b|inscription", re.I)
RECENT = 5      # ancienneté des annales proposées, en années
SEUIL, LISTE = 4.2, 0.65      # ressemblance au programme ; part des liens au-delà de laquelle une page n'est qu'un sommaire


class Robots:
    def __init__(self, racine):
        self.rp, self.plans = urllib.robotparser.RobotFileParser(), []
        code, _, _, corps = ouvrir(racine + "/robots.txt", octets=200000)
        t = corps.decode("utf-8", "replace") if code == 200 and not corps.lstrip()[:1] == b"<" else ""
        self.rp.parse(t.split("\n"))
        self.rp.modified()
        self.plans = [x.strip() for x in re.findall(r"(?im)^sitemap:\s*(\S+)", t)]

    def permet(self, url):
        return self.rp.can_fetch(NOM_ROBOT, url)


class Exploration:
    """Une exploration tourne en arrière-plan ; l'écran en lit l'avancement."""

    def __init__(self, projet, sources=None, limite=40, trier=False):
        self.p, self.limite, self.trier, self.tri = projet, limite, trier, None
        self.sources = [s for s in projet.table("sources") if s["type"] != "video" and s["url"] and (not sources or s["id"] in sources)]
        self.cl = Classeur(projet)
        site = projet.site()
        self.types, self.matieres = site["types_ressources"], Matieres(site)
        self.faculte = {m for d in site["domaines"] for m in mots(d["nom"]) if " " not in m}
        self.verrou, self.fini, self.arret, self.journal, self.nb, self.fermes = threading.Lock(), False, False, {}, 0, {}
        self.cand = projet.candidats()
        self.connus = {normaliser(o["url"]) for t in ("ressources", "documents", "ecartes") for o in projet.table(t)} | {normaliser(u) for u in self.cand}
        self.debut = time.time()
        from .tri import Trieur
        from . import audit
        self.trieur = Trieur(projet)
        # concours de toutes les disciplines (agrégation, CAPES, ENS…) : n'en retenir que les épreuves du domaine
        sect = lire_json(projet.dossier / "etat-des-lieux.json", {}).get("secteurs", [])
        larges = {o["nom"] for o in audit.concours(sect) if len(o["secteurs"].split()) >= 8}
        cles = [m.replace("-", "[^a-z0-9]+") for o in audit.disciplines() if o["code"] in sect for m in o["mots"].split() if len(m) > 3] + [re.escape(sans_accents(d["nom"])) for d in site["domaines"]]
        filtre = re.compile(r"(?<![a-z])(%s)" % "|".join(cles)) if cles else None
        # diplôme d'un niveau donné (brevet, CAP, bac…) : les mots d'un autre niveau écartent le document
        hors = [o.get("hors", "") for o in audit.disciplines() if o["code"] in sect]
        self.hors = re.compile(hors[0]) if len(hors) == 1 and hors[0] else None
        self.filtres = {s["id"]: filtre for s in self.sources if s["remarque"].startswith("concours : ") and s["remarque"][11:] in larges}
        # pages regroupant plusieurs concours : le catalogue dit quels mots retenir
        self.sites_concours = {"concours : " + o["nom"]: o["site"] for o in audit.concours(sect)}
        self.retenir = {s["id"]: re.compile(o["retenir"], re.I) for s in self.sources for o in audit.concours(sect) if o.get("retenir") and s["remarque"] == "concours : " + o["nom"]}

    def lancer(self):
        threading.Thread(target=self.tout, daemon=True).start()
        return self

    def tout(self):
        try:
            menage()
            with cf.ThreadPoolExecutor(max_workers=16) as ex:
                list(ex.map(self.site, self.sources))
            self.enregistrer()
            with VERROU:      # les sites fermés aux robots restent signalés, pour y choisir soi-même ses liens
                et = self.p.etat()
                et["fermes"] = sorted((set(et.get("fermes", [])) | {i for i, f in self.fermes.items() if f}) - {i for i, f in self.fermes.items() if not f})
                self.p.ecrire_etat(et)
            if self.trier:
                from .tri import Tri
                self.tri = Tri(self.p)
                self.tri.trier()
        finally:
            self.enregistrer()
            menage()      # les documents lus occupent de la place : on n'en garde que les derniers
            self.fini = True

    def enregistrer(self):
        with VERROU, self.verrou:
            frais = self.p.candidats()      # l'utilisateur a pu valider pendant ce temps
            for u, x in self.cand.items():
                if u not in frais:
                    frais[u] = x
            self.p.ecrire_candidats(frais)

    def dire(self, s, t):
        self.journal[s["id"]] = t

    def site(self, s):
        hotes = {hote(s["url"])} | {h.lower() for h in s["hotes"].split()}
        racines = tuple("." + ".".join(h.split(".")[-2:]) for h in hotes) if s["type"] == "universite" else ()      # les facultés ont souvent leur propre adresse : droit.univ-…
        p = urllib.parse.urlsplit(s["url"])
        racine = "%s://%s" % (p.scheme, p.netloc)
        try:
            rob = Robots(racine)
        except Exception:
            rob = None
        concours = s["type"] == "officiel"      # site d'un concours : on n'y cherche que les annales
        file, vues, vus_chap = [dict(u=s["url"], lib=s["nom"], prof=0, score=0, chap=None)], {normaliser(s["url"])}, {}
        faites = gardes = echecs = nb_html = 0
        fermes = annales = 0      # documents que le tri rangera d'office, annales
        general = self.trieur.genre.get(s["id"], "cours") != "cours" and s["id"] not in self.trieur.propre
        pause = PAUSE
        fond, lues, titres = set(), collections.Counter(), {}

        filtre, precise = self.filtres.get(s["id"]), bool(urllib.parse.urlsplit(s["url"]).path.strip("/"))
        retenir, regles_robots = self.retenir.get(s["id"]), {racine: rob}
        # annales d'un concours prises hors de son site officiel (prépa, magazine) : on ne quitte pas les pages indiquées
        bout = lambda v: ".".join(hote(v).split(".")[-2:])
        officiel, depuis = self.sites_concours.get(s["remarque"], ""), []
        for y in [s["url"]] + s["veille"].split():
            y = y.lstrip("+").rstrip("/")
            depuis += [y] + ([y.rpartition("/")[0] + "/"] if y.count("/") >= 5 else [])

        def permis(u):
            """Les consignes aux robots de chaque hôte (une source peut en avoir plusieurs)."""
            q = urllib.parse.urlsplit(u)
            r = "%s://%s" % (q.scheme, q.netloc)
            if r not in regles_robots:
                try:
                    regles_robots[r] = Robots(r)
                except Exception:
                    regles_robots[r] = None
            return not regles_robots[r] or regles_robots[r].permet(u)

        def proposer(v, lib, prof, minimum=0.0, page=""):
            """Met une page dans la file d'attente si elle paraît utile ; une annale officielle est proposée tout de suite."""
            nonlocal gardes, annales
            k, chemin = normaliser(v), urllib.parse.urlsplit(v).path
            pdf = bool(re.search(r"\.pdf($|\?)", v, re.I))
            # une page d'annales de concours renvoie souvent à des documents hébergés ailleurs : ils comptent
            ailleurs = concours and pdf and ANNALE_SURE.search(sans_accents(lib)) and PAGE_ANNALES.search(sans_accents(page))
            if k in vues or not v.startswith("https://") or hote(v) not in hotes and not ailleurs and not ("." + hote(v)).endswith(racines or ("\0",)) or url_interdite(v) or IGNORER.search(v) or not (concours and pdf) and ACTUALITE.search(chemin) or len(file) > 1500:
                return
            nom = lib + " " + re.sub(r"[-_/.+%]+", " ", urllib.parse.unquote(chemin))
            if concours:
                lib = re.sub(r"^nom du fichier\s*:\s*|\s*extension du fichier\s*:.*$", "", lib, flags=re.I).replace("_", " ").strip()
                mat = bool(self.matieres.noter(nom))
                if filtre:
                    mat = bool(filtre.search(sans_accents(nom)))
                if retenir and pdf and not retenir.search(sans_accents(nom)):
                    return
                if pdf:
                    vues.add(k)
                    fic = re.sub(r"(-[0-9a-f]{12,}(\.\d+)?)?\.pdf$", "", urllib.parse.unquote(v.rsplit("/", 1)[-1]), flags=re.I)
                    fic = " ".join(re.sub(r"-{2,}", " — ", fic).replace("_", " ").split())
                    # sur le site d'un concours, un document compte s'il vient d'une page d'annales, ou s'il porte lui-même le nom d'une annale
                    vrai = ANNALE_SURE.search(sans_accents(nom)) or not precise and mat or PAGE_ANNALES.search(sans_accents(page))
                    if vrai and (mat or not filtre and (ANNALES.search(nom) or PAGE_ANNALES.search(sans_accents(page)))) and self.garder(s, v, self.meilleur(fic, lib), lib, "", "pdf", 0, page):
                        gardes += 1
                        annales += not self.trieur.annale(v, self.cand[v])["manque"]
                    return
                ici = re.match("(%s)([/?#]|$)" % "|".join(re.escape(y) for y in depuis if not y.endswith("/")), v) or v.startswith(tuple(y for y in depuis if y.endswith("/")))
                an = prof == 1 and bout(v) == bout(s["url"]) and ANNALES.search(lib) and re.search(r"\b20\d\d\b", lib)      # « Brevet 2025 — 14 sujets » : la page d'une année
                if officiel and not an and (not ici and bout(v) != bout(officiel) or precise and prof < 9 and not ici and not ANNALES.search(nom)):
                    return
                suite = prof < 9 and re.search(r"[?&]page=\d+|/page/\d+", v)      # page suivante d'une liste
                score, chap = 4 if suite else 3 * bool(ANNALES.search(nom)) + 2 * mat, None
            else:
                x = self.cl.noter(re.sub(r"\d+", " ", nom))
                chap, score = (x[0] if x else (None, 0))
                score += 1.5 if pdf and score else 0
                if prof < 3 and racines and self.faculte & set(mots(lib)) and re.search(r"facult|ufr|\becole|institut|departement|iej|ressource|cours|annale", sans_accents(lib)):
                    score += 6      # « Faculté de droit », « Département de philosophie »
                if PRESENTATION_URL.search(chemin):
                    score *= .4
            if score > minimum or prof == 1:
                vues.add(k)
                file.append(dict(u=v, lib=lib, prof=prof, score=score, chap=chap, page=page))
        for u in s["veille"].split():
            u = u.lstrip("+")
            if u.startswith("https://") and normaliser(u) not in vues:
                vues.add(normaliser(u))
                file.append(dict(u=u, lib=s["nom"], prof=0, score=0, chap=None))
        # le plan du site (sitemap), quand il existe : les adresses dont les mots ressemblent au programme
        for x in self.plan(rob, racine)[:4000]:
            proposer(x, "", 2, 1.2)
        while file and echecs < 4 and not self.arret:
            # l'outil insiste là où il trouve, et quitte vite ce qui ne donne rien
            riche = fermes + annales >= max(6, 0.3 * faites)
            if faites >= self.limite * (3 if riche else 2 if not general and not concours else 1) or self.trier and general and faites >= 12 and not fermes and not annales:
                break
            # d'abord les pages d'entrée, puis les plus prometteuses, en variant les chapitres
            x = min(file, key=lambda o: (o["prof"] > 0, -o["score"] * 0.75 ** vus_chap.get(o["chap"], 0)))
            file.remove(x)
            prof, u, lib = x["prof"], x["u"], x["lib"]
            if x["chap"]:
                vus_chap[x["chap"]] = vus_chap.get(x["chap"], 0) + 1
            if not permis(u):
                continue
            if faites:
                time.sleep(pause)
            faites += 1
            try:
                f, typ = telecharger(u, frais=20)
                echecs = 0
            except Exception:      # un site trop sollicité coupe la connexion : on attend, puis on ralentit
                echecs += 1
                pause = min(5, pause * 2)
                time.sleep(6 * echecs)
                continue
            try:
                if typ == "pdf":
                    L = pages_pdf(f)
                    texte, liens = " ".join(L[:3])[:6000], []
                    nbp = len(L)
                elif typ == "html":
                    texte, liens = page_html(f, u)
                    nbp = 0
                    # ce que le site répète de page en page (menus, pied de page) est ôté du texte
                    lues.update(set(texte.split("\n")))
                    nb_html += 1
                    fond = {a for a, n in lues.items() if n >= 3 and n >= 0.3 * nb_html}
                    texte = "\n".join(a for a in texte.split("\n") if a not in fond)
                else:
                    continue
            except Exception:
                continue
            if typ == "html":
                titre = self.titre(f, fond) or lib
                page = urllib.parse.unquote(urllib.parse.urlsplit(u).path) + " " + titre
                if prof and not PAGE_ANNALES.search(sans_accents(page)):
                    page += " " + lib      # « Brevet 2025 », atteinte par « Brevet 2025 — 14 sujets — 14 corrigés »
                for v, l in liens:
                    proposer(v.split("#", 1)[0], l, prof + 1, 0.4, page)
            elif len(lib) > 6 and self.cl.noter(lib) == [] and self.cl.noter(self.titre_pdf(texte)):
                titre = self.titre_pdf(texte)      # « le diaporama associé » : la première ligne du document en dit plus
            else:
                titre = lib if len(lib) > 6 and not re.search(r"(^| — )(télécharger|pdf|ici|lien|voir|lire)\b", lib, re.I) else self.titre_pdf(texte) or lib
            k = sans_accents(max(re.split(r" [|–—»] ", unicodedata.normalize("NFKC", titre)), key=len)).strip()
            sommaire = typ == "html" and sum(len(l) for _, l in liens if l not in fond) > LISTE * max(1, len(texte))
            if prof > 0 and not sommaire and (not concours or typ == "pdf") and titres.setdefault(k, u) == u and (not concours or not filtre or filtre.search(sans_accents(titre + " " + lib))) and self.garder(s, u, titre, lib, texte, typ, nbp, x.get("page", "")):
                gardes += 1
                x = self.cand.get(u, {})
                if x.get("genre") == "annale":
                    annales += not self.trieur.annale(u, x)["manque"]
                elif x and self.trieur.cours(u, x)[0] == "range":
                    fermes += 1
            self.dire(s, "%d page(s) lue(s), %d document(s) proposé(s)" % (faites, gardes))
            if faites % 10 == 0:
                self.enregistrer()
        ferme = not gardes and faites - echecs < 2 and not self.arret
        self.fermes[s["id"]] = ferme
        self.dire(s, "terminé : %d page(s) lue(s), %d document(s) proposé(s)%s" % (faites, gardes, " — ce site refuse d'être lu par un programme : y choisir soi-même ses liens" if ferme else " — le site ne répond plus" if echecs >= 4 else ""))
        self.enregistrer()

    def plan(self, rob, racine):
        out, a_lire = [], (rob.plans if rob else [])[:2] or [racine + "/sitemap.xml"]
        n = 0
        while a_lire and n < 5:
            u = a_lire.pop(0)
            n += 1
            code, _, _, corps = ouvrir(u, octets=None, delai=20)
            if code != 200 or b"<" not in corps[:200]:
                continue
            L = [x.replace("&amp;", "&") for x in re.findall(r"<loc>\s*(?:<!\[CDATA\[)?(https://[^<\]\s]+)", corps.decode("utf-8", "replace"))]
            if b"<sitemapindex" in corps[:600]:
                a_lire += [x for x in L if not re.search(r"categ|tag|author|image|user|taxonom", x, re.I)][:4]
            else:
                out += L
            time.sleep(0.5)
        return out

    @staticmethod
    def titre(f, fond=()):
        t = re.sub(r"(?is)<(script|style|noscript|iframe|button)\b.*?</\1\s*>|<a\b[^>]*(share|partage|tweet)[^>]*>.*?</a>|<!--.*?-->", " ", decoder(f.read_bytes())[:200000])
        for rx in (r"<h1[^>]*>(.*?)</h1>", r"<title[^>]*>(.*?)</title>"):
            m = re.search(rx, t, re.S | re.I)
            if m:
                x = " ".join(html.unescape(re.sub(r"<[^>]+>", " ", m.group(1))).split())
                morceaux = [y.strip() for y in re.split(r" [|–—»·-] ", x)]
                x = x if len(morceaux) == 1 else " – ".join(y for y in morceaux if y not in fond and len(y) > 3) if rx.startswith("<h1") else morceaux[0]
                x = x.strip(" »«|–—:-")
                if len(x) > 4 and x not in fond:
                    return x[:140]
        return ""

    @staticmethod
    def meilleur(fic, lib):
        """Du nom du fichier et du texte du lien, celui qui en dit le plus."""
        n = lambda t: len([w for w in re.findall(r"[^\W\d_]{4,}", t) if not re.match(r"t[ée]l[ée]charg", w, re.I)])
        net = re.sub(r"\s*\([\d.,]+ *[KMG]o?B?\)$|^(t[ée]l[ée]charger\s+)+(le |la |les )?", "", lib, flags=re.I).strip(" ,;–—-")
        if re.fullmatch(r"[0-9a-f _-]{16,}", fic) or not re.search(r"[A-Za-z]{3}", fic):
            return net or lib
        if len(net) < 90 and re.search(r"[^\W\d_]{4,}.* \d+(er)? [a-zéû]{3,9} 20\d\d\b", net):      # « Asie 9 juin 2025 » vaut mieux que « Brevet Asie 9 06 2025 FH2 »
            return net
        return net if n(net) >= 3 and n(net) >= n(fic) and len(net) < 140 else fic

    @staticmethod
    def titre_pdf(texte):
        for x in texte.split("\n"):
            x = " ".join(x.split())
            if 8 < len(x) < 110 and len(re.findall(r"[A-Za-zÀ-ÿ]{3,}", x)) >= 2:
                return x
        return ""

    def garder(self, s, url, titre, lib, texte, typ, nbp, page=""):
        """Retient le document s'il ressemble au programme, ou si c'est une annale d'un site officiel."""
        if normaliser(url) in self.connus:
            return False
        if self.hors and self.hors.search(sans_accents(re.sub(r"[-_/.+%]+", " ", titre + " " + lib + " " + urllib.parse.unquote(urllib.parse.urlsplit(url).path)))):
            return False
        court = " ".join(texte.split())
        notes = self.cl.noter(titre + " " + lib, court[:5000])
        nature, annee = nature_devinee(url, titre + " " + lib), annee_devinee(url, titre + " " + lib)
        if s["type"] == "officiel":      # l'année ou la nature, à défaut, se lisent sur la page qui renvoie au document
            annee = annee or annee_devinee("", page)
            nature = nature or ("enonce" if re.search(r"sujet|annale|epreuve", sans_accents(page)) else "rapport" if "rapport" in sans_accents(page) else "")
        nom = urllib.parse.unquote(url.rsplit("/", 1)[-1]) + " " + titre + " " + lib
        annale = s["type"] == "officiel" and typ == "pdf" and bool(nature or annee) and not ACTUALITE.search(nom + " ") and not ADMIN.search(re.sub(r"[_-]+", " ", sans_accents(nom))) and not ADMIN_DOC.search(sans_accents(nom).replace("_", " "))
        if annale and annee and int(annee) < datetime.date.today().year - RECENT:
            return False
        if not annale:
            if presentation(url, titre, court[:6000]) or s["type"] == "officiel" or ACTUALITE.search(urllib.parse.urlsplit(url).path) or not notes or notes[0][1] < SEUIL or typ == "html" and len(court) < 1200:
                return False
            if LISTES.search(url) or not self.cl.proche(notes[0][0], titre + " " + court[:5000]):
                return False
        self.connus.add(normaliser(url))
        with self.verrou:
            self.cand[url] = {"titre": titre or lib or url.rsplit("/", 1)[-1], "lien": lib[:120], "texte": court[:1800], "source": s["id"], "genre": "annale" if annale else "cours", "doc": typ, "pages": nbp,
                              "notes": notes[:4], "type": type_devine(url, titre + " " + lib, self.types), "nature": nature, "annee": annee, "etat": "", "ouvert": bool(texte) and not force(url), "le": datetime.date.today().isoformat()}
            self.nb += 1
        return True
