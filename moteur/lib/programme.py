"""Tirer un programme (parties, chapitres, notions) d'un PDF officiel ou d'un texte collé, sans intelligence artificielle.

Le plan proposé est toujours relu et corrigé par l'utilisateur, dans une zone de texte :

    # Module 1 — Les fondements        (une partie)
    1.1 Les fondements de l'économie   (un chapitre)
    - Les acteurs                      (une notion)
"""
import re

from .classer import sans_accents, mots
from .donnees import slug

NUM = re.compile(r"^((?:chapitre|thème|theme|partie|module|titre|section|axe|séquence|sequence)\s+)?([IVX]{1,5}|\d{1,2}|[A-H])((?:[.\-]\d{1,2})*)\s*[.):–—\-]?\s+(?=\S)", re.I)
PUCE = re.compile(r"^[-•▪●–·*o]\s+")
BRUIT = re.compile(r"^(page\s*)?\d+(\s*/\s*\d+)?$|©|https?://|bulletin officiel|sommaire|table des mati", re.I)


def niveau(num):
    """I, II… : 1 ; 1, A : 2 ; 1.1 : 3"""
    tete, suite = num[0], num[1]
    return (1 if re.fullmatch(r"[IVX]+", tete) else 2) + suite.count(".") + suite.count("-")


def extraire(pages, debut=1, fin=None):
    """Propose un plan (texte) à partir des pages d'un programme : lignes numérotées, puces. Vide si rien n'est reconnu."""
    tit, nums = [], []
    for x in "\n".join(pages[debut - 1:fin]).split("\n"):
        x = " ".join(x.replace("\u00a0", " ").split())
        if not 4 < len(x) < 140 or BRUIT.search(x):
            continue
        m = NUM.match(x)
        if m:
            reste = x[m.end():].strip(" .:–—-")
            if len(reste) < 4 or reste[0].islower() or reste.count(",") > 4 or reste.endswith((",", ";")):
                continue
            nums.append(niveau((m.group(2), m.group(3) or "")))
            tit.append((nums[-1], (m.group(1) or "") + m.group(2) + (m.group(3) or ""), reste))
        elif PUCE.match(x) and tit and len(x) < 110:
            tit.append((9, "", PUCE.sub("", x).strip(" .;")))
    if not tit:
        return ""
    vus = sorted(set(nums))
    chap = vus[0] if len(vus) == 1 else vus[1] if len(vus) > 2 or nums.count(vus[0]) < 4 and nums.count(vus[1]) > 2 else vus[0]
    out, fait = [], set()
    for n, num, t in tit:
        k = sans_accents(t)
        if k in fait:
            continue
        fait.add(k)
        out.append("# " + t if n < chap else "%s %s" % (num, t) if n == chap else "- " + t)
    return "\n".join(out)


def ecrire_plan(prog):
    """Le plan d'un programme déjà enregistré, sous la forme modifiable."""
    out, partie = [], None
    for c in (prog or {}).get("chapitres", []):
        if c.get("partie") and c["partie"] != partie:
            partie = c["partie"]
            out.append("# " + partie)
        out.append(("%s %s" % (c["num"], c["titre"])) if c.get("num") else c["titre"])
        out += ["- " + n["titre"] for n in c.get("notions", [])]
    return "\n".join(out)


def lire_plan(texte, prefixe, ancien=None):
    """Texte → chapitres. Les identifiants déjà attribués (même titre) sont gardés : les liens restent rattachés."""
    avant = {}
    for c in (ancien or {}).get("chapitres", []):
        avant[sans_accents(c["titre"])] = c
        for n in c.get("notions", []):
            avant[sans_accents(n["titre"])] = n
    pris = {x["id"] for x in avant.values()}
    chap, partie = [], ""

    def ident(titre, base):
        o = avant.get(sans_accents(titre))
        if o:
            return o["id"]
        n = 1
        while "%s%d" % (base, n) in pris:
            n += 1
        pris.add("%s%d" % (base, n))
        return "%s%d" % (base, n)

    def garder(titre):
        o = avant.get(sans_accents(titre))
        return {k: v for k, v in (o or {}).items() if k not in ("id", "num", "titre", "partie", "notions")}
    for x in texte.replace("\r", "").split("\n"):
        x = " ".join(x.split())
        if not x:
            continue
        if x.startswith("#"):
            partie = x.lstrip("# ")
        elif PUCE.match(x) and chap:
            t = PUCE.sub("", x).strip()
            chap[-1]["notions"].append(dict({"id": ident(t, chap[-1]["id"] + "n"), "titre": t}, **garder(t)))
        else:
            m = re.match(r"((?:[IVX]{1,5}|\d{1,2})(?:\.\d{1,2})*(?=[.)\s])|[A-H](?:\.\d{1,2})*(?=[.)]))[.)]?\s+(?=\S)", x)
            num, t = (m.group(1), x[m.end():]) if m else ("", x)
            c = dict({"id": ident(t, prefixe), "num": num, "titre": t}, **garder(t))
            if partie:
                c["partie"] = partie
            c["notions"] = []
            chap.append(c)
    return chap


def prefixe(f, d):
    """Début des identifiants de chapitre ; jamais raccourci, sinon deux matières au nom voisin (« Philosophie antique », « Philosophie contemporaine ») se confondent."""
    return re.sub(r"[^a-z0-9]", "", slug("%s%s" % (f, d))) + "c"


def enrichir(chapitres, texte):
    """Ajoute à chaque chapitre les mots que le programme officiel emploie sous son titre : le classement y gagne beaucoup."""
    lignes = [" ".join(x.split()) for x in texte.split("\n")]
    lm = [set(m for m in mots(x) if " " not in m) for x in lignes]
    pos = []
    depart = 0
    for c in chapitres:
        t = set(m for m in mots(c["titre"]) if " " not in m)
        meilleur, ou = 0, None
        for i in range(len(lignes)):
            if not t or len(lignes[i]) > 170:
                continue
            deux = lm[i] | (lm[i + 1] if i + 1 < len(lm) else set())
            s = len(t & deux) / len(t) - 0.02 * max(0, len(deux) - len(t)) + (0.15 if i >= depart else 0)
            if s > meilleur:
                meilleur, ou = s, i
        if ou is not None and meilleur > 0.75:
            depart = ou
            pos.append((ou, c))
    pos.sort(key=lambda x: x[0])
    for k, (i, c) in enumerate(pos):
        fin = min(pos[k + 1][0] if k + 1 < len(pos) else i + 90, i + 140)
        w = []
        for x in lignes[i:fin]:
            w += [m for m in re.findall(r"[A-Za-zÀ-ÿœ’'-]{4,}", x)]
        vus, garde = set(), []
        for m in w:
            k2 = sans_accents(m)[:7]
            if k2 not in vus:
                vus.add(k2)
                garde.append(m.lower())
        c["mots"] = " ".join(garde[:160])
    return len(pos)
