"""Contrôle des liens, un par un : HEAD, puis GET avant de déclarer un lien cassé, puis curl en dernier recours.

Verdicts : ok · casse · telechargement · connexion · http · page (une page au lieu du PDF attendu) · refuse (le site refuse
les robots : à ouvrir soi-même) · panne (site muet ou en erreur : à revoir).
Seuls casse, telechargement, connexion et http empêchent l'export.

« cadre » (oui ou non) dit si le document peut s'afficher à côté de la page : voir affichage.py.
"""
import concurrent.futures as cf
import datetime
import html
import json
import re
import shutil
import socket
import ssl
import subprocess
import threading
import time
import urllib.error
import urllib.parse
import urllib.request

from . import affichage
from .donnees import dire, ecrire_json, lire_texte
from .regles import CONNEXION, hote

PAR_SITE = 200      # adresses d'un même site contrôlées en une fois, au plus
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"
TETES = {"User-Agent": UA, "Accept": "*/*", "Accept-Language": "fr-FR,fr;q=0.9"}


def adresses(projet):
    """Toutes les adresses externes servies par le site → {adresse sans ancre: [où]}"""
    d = {}

    def met(u, ou):
        if u and u.startswith("http"):
            d.setdefault(u.split("#", 1)[0], []).append(ou)
    for o in projet.table("ressources"):
        if o["etat"] != "retire":
            met(o["url"], "P1 " + o["cible"])
    for o in projet.table("documents"):
        if o["etat"] not in ("retire", "disparu"):
            met(o["url"], "P2 " + o["epreuve"])
    for o in projet.table("sources"):
        met(o["url"], "source " + o["id"])
    for o in projet.table("calendrier"):
        met(o["url"], "calendrier")
    for k, p in projet.programmes().items():
        met((p.get("officiel") or {}).get("url"), "programme %s--%s" % k)
    s = projet.site()
    for x in s.get("liens_accueil", []) + s["banques"]:
        met(x.get("url") or x.get("site"), "site.json")
    for f in (projet.donnees / "infos").glob("*.md"):
        for u in re.findall(r"\]\((https?://[^)\s]+)\)", lire_texte(f)):
            met(u, "infos " + f.stem)
    for f in (projet.donnees / "labos").glob("*.json"):
        for u in re.findall(r'"(https?://[^"\s]+)"', lire_texte(f)):
            met(u, "labo " + f.stem)
    return d


def _ascii(u):
    p = urllib.parse.urlsplit(u)
    return urllib.parse.urlunsplit((p.scheme, p.netloc if p.netloc.isascii() else p.netloc.encode("idna").decode(),
                                    urllib.parse.quote(p.path, safe="/%:@!$&'()*+,;=~-._"), urllib.parse.quote(p.query, safe="=&%/:@!$'()*+,;?~-._"), ""))


FIL = threading.local()      # propre à chaque contrôle en cours : une redirection refuse-t-elle l'affichage dans une autre page ?


def _tetes(paires):
    """Entêtes en minuscules ; les règles d'affichage peuvent venir en plusieurs lignes, toutes valables."""
    d = {}
    for k, v in paires:
        k = k.strip().lower()
        d[k] = d[k] + ", " + v.strip() if k in d and k in ("x-frame-options", "content-security-policy") else v.strip()
    return d


class _Redir(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        FIL.refus = getattr(FIL, "refus", False) or affichage.refuse(_tetes(headers.items()))
        return super().redirect_request(req, fp, code, msg, headers, _ascii(newurl))


OUVREUR = urllib.request.build_opener(_Redir)


def ouvrir(url, methode="GET", octets=4096, delai=25):
    """→ (code, entêtes, adresse finale, premiers octets) ; code 0 = pas de réponse (entêtes = {"erreur": …})"""
    FIL.refus = False
    try:
        req = urllib.request.Request(_ascii(url), headers=dict(TETES), method=methode)
        with OUVREUR.open(req, timeout=delai) as r:
            corps = b"" if methode == "HEAD" else (r.read() if octets is None else r.read(octets))
            return r.status, dict(_tetes(r.headers.items()), **({"x-cadre": "non"} if FIL.refus else {})), r.geturl(), corps
    except urllib.error.HTTPError as e:
        return e.code, {k.lower(): v for k, v in (e.headers or {}).items()}, e.geturl() or url, b""
    except (urllib.error.URLError, socket.timeout, ssl.SSLError, ConnectionError, OSError, ValueError) as e:
        return 0, {"erreur": str(getattr(e, "reason", e))[:160]}, url, b""
    except Exception as e:   # réponse malformée du serveur
        return 0, {"erreur": type(e).__name__}, url, b""


def ouvrir_curl(url, octets=4096):
    """Dernier recours : curl, qui complète les certificats et passe là où Python est refusé."""
    if not shutil.which("curl"):
        return 0, {"erreur": "curl absent"}, url, b""
    try:
        p = subprocess.run(["curl", "-sSL", "--max-time", "30", "--max-redirs", "8", "-A", UA, "-H", "Accept-Language: fr-FR,fr;q=0.9", *(["-r", "0-%d" % (octets - 1)] if octets else []),
                            "-D", "-", "-o", "-", "-w", "\n%{http_code} %{url_effective}", "--", _ascii(url)], capture_output=True, timeout=45)
    except (subprocess.TimeoutExpired, OSError):
        return 0, {"erreur": "délai dépassé"}, url, b""
    brut, _, fin = p.stdout.rpartition(b"\n")
    try:
        code, final = fin.decode("utf-8", "replace").split(" ", 1)
        code = int(code)
    except ValueError:
        return 0, {"erreur": p.stderr.decode("utf-8", "replace")[:160]}, url, b""
    if p.returncode and not code:
        return 0, {"erreur": p.stderr.decode("utf-8", "replace").strip()[:160]}, url, b""
    blocs = brut.split(b"\r\n\r\n")
    tetes, i, refus = {}, 0, False
    while i < len(blocs) and blocs[i].startswith(b"HTTP/"):
        refus = refus or affichage.refuse(tetes)      # celles des redirections
        tetes = _tetes(x.split(":", 1) for x in blocs[i].decode("latin-1").split("\r\n")[1:] if ":" in x)
        i += 1
    if refus:
        tetes["x-cadre"] = "non"
    return code, tetes, final, b"\r\n\r\n".join(blocs[i:])[:octets]


def _video(url):
    m = re.search(r"(?:v=|youtu\.be/|/shorts/|/embed/|/live/)([\w-]{11})", url)
    if not m:
        return None
    q = "https://www.youtube.com/oembed?format=json&url=" + urllib.parse.quote("https://www.youtube.com/watch?v=" + m.group(1), safe="")
    code, t, _, corps = ouvrir(q, octets=None)
    if code == 200:
        try:
            o = json.loads(corps.decode("utf-8", "replace"))
        except ValueError:
            o = {}
        return {"verdict": "ok", "code": 200, "type": "vidéo", "titre": o.get("title", ""), "auteur": o.get("author_name", ""), "cadre": "oui"}
    if code == 401:
        return {"verdict": "ok", "code": 401, "type": "vidéo", "titre": "(lecture hors de YouTube interdite)", "cadre": "non"}
    return {"verdict": "casse" if code in (400, 403, 404) else "panne", "code": code, "type": "vidéo"}


def juger(url):
    h = hote(url)
    if h in ("youtube.com", "m.youtube.com", "youtu.be") and not re.search(r"/(@|c/|channel/|user/|playlist)", url):
        v = _video(url)
        if v:
            return v
    code, t, final, corps = ouvrir(url, "HEAD")
    if code == 429 or t.get("x-amzn-waf-action"):      # le site se protège des programmes : ne pas insister
        return {"code": code, "type": "", "verdict": "refuse", "protege": True}
    pdf = bool(re.search(r"\.pdf($|\?)", url, re.I))
    if code not in (200, 206) or pdf or "content-type" not in t or t["content-type"].lower().startswith("text/"):
        c2, t2, f2, corps2 = ouvrir(url, "GET", 8192 if pdf else 98304)
        if c2 or not code:
            code, t, final, corps = c2, t2, f2, corps2
    if code not in (200, 206):
        c3, t3, f3, corps3 = ouvrir_curl(url, 8192)
        if c3:
            code, t, final, corps = c3, t3, f3, corps3
    ct = t.get("content-type", "").split(";")[0].strip().lower()
    r = {"code": code, "type": ct}
    if final and final.split("#")[0] != url:
        r["final"] = final
    if not code:
        r["erreur"] = t.get("erreur", "")
        r["verdict"] = "casse" if re.search(r"getaddrinfo|name or service|not resolve|11001", r["erreur"], re.I) else "panne"
        return r
    if t.get("x-amzn-waf-action"):
        r.update(verdict="refuse", protege=True)
    elif code in (404, 410):
        r["verdict"] = "casse"
    elif code == 401 or (code == 200 and CONNEXION.search(final or "")):
        r["verdict"] = "connexion"
    elif code in (403, 405, 406, 429, 451, 999):
        r["verdict"] = "refuse"
    elif code >= 400:
        r["verdict"] = "panne"
    elif (final or "").startswith("http://"):
        r["verdict"] = "http"
    elif "attachment" in t.get("content-disposition", "").lower():
        r["verdict"] = "telechargement"
    elif corps[:5] == b"%PDF-" or ct == "application/pdf":
        r["verdict"], r["type"] = "ok", "application/pdf"
    elif "html" in ct or corps.lstrip()[:15].lower().startswith((b"<!doctype html", b"<html")):
        m = re.search(rb"<title[^>]*>(.*?)</title>", corps, re.I | re.S)
        titre = " ".join(html.unescape(m.group(1).decode("utf-8", "replace")).split())[:120] if m else ""
        r["titre"] = titre
        if re.search(r"\b404\b|not found|(page|document|fichier|contenu|article|ressource)s? (est |demandée? |n.est )*(introuvable|non trouv)|^\W*introuvable", titre, re.I):
            r["verdict"] = "casse"
        elif pdf:
            r["verdict"] = "page"
        else:
            r["verdict"] = "ok"
    else:
        r["verdict"] = "ok"
    if r["verdict"] == "ok":
        r["cadre"] = affichage.cadre(t, corps, r["type"] == "application/pdf")
    return r


def controler(projet, tout=False, urls=None, jours=7, muet=False):
    """Contrôle les adresses ; les sites différents en parallèle, les pages d'un même site l'une après l'autre."""
    d = {u: ["à l'essai"] for u in urls} if urls else adresses(projet)
    etat = projet.liens() if projet else {}
    ce_jour = datetime.date.today()

    def ancien(u):
        x = etat.get(u)
        if not x or x.get("verdict") not in ("ok", "refuse") or (x["verdict"] == "ok" and "cadre" not in x):
            return True
        try:
            return (ce_jour - datetime.date.fromisoformat(x["date"])).days >= jours
        except (KeyError, ValueError):
            return True
    a_faire = [u for u in d if tout or urls or ancien(u)]
    par_hote = {}
    for u in a_faire:
        par_hote.setdefault(hote(u), []).append(u)
    if not urls:      # jamais plus de PAR_SITE adresses d'un même site à la fois : les moins récemment vérifiées d'abord, les autres la prochaine fois
        for h in par_hote:
            par_hote[h] = sorted(par_hote[h], key=lambda u: (etat.get(u) or {}).get("date", ""))[:PAR_SITE]
        a_faire = [u for L in par_hote.values() for u in L]
    t0, n = time.time(), [0]

    def serie(L):
        out, muets, proteges = [], 0, 0
        pause = 0.4 if len(L) < 15 else 1.2   # un site trop sollicité coupe la connexion
        for i, u in enumerate(L):
            if proteges >= 3:      # le site refuse désormais les programmes : le reste attendra le prochain contrôle
                n[0] += 1
                continue
            if muets >= 3:
                out.append((u, {"verdict": "panne", "code": 0, "erreur": "site muet trois fois de suite : pages suivantes non essayées", "date": ce_jour.isoformat()}))
                n[0] += 1
                continue
            if i:
                time.sleep(pause)
            r = juger(u)
            if r["verdict"] in ("panne", "casse") and r.get("code") != 404:
                time.sleep(2)
                r2 = juger(u)
                r = r2 if r2["verdict"] == "ok" else r
            r["date"] = ce_jour.isoformat()
            proteges = proteges + 1 if r.pop("protege", False) else 0
            muets = muets + 1 if r["verdict"] == "panne" and not r.get("code") else 0
            out.append((u, r))
            n[0] += 1
            if not muet and n[0] % 25 == 0:
                dire("  %d / %d liens contrôlés (%d s)" % (n[0], len(a_faire), time.time() - t0))
        return out
    nouveaux, vus = {}, None
    with cf.ThreadPoolExecutor(max_workers=10) as ex:
        for lot in ex.map(serie, par_hote.values()):
            for u, r in lot:
                nouveaux[u] = r
    if urls:
        res = nouveaux
    else:
        res = {u: nouveaux.get(u, etat.get(u)) for u in d if nouveaux.get(u) or etat.get(u)}
        ecrire_json(projet.controles / "liens.json", res)
        vus = affichage.relever(projet, res, d)
    compte = {}
    for u in d:
        v = res.get(u, {}).get("verdict", "non contrôlé")
        compte[v] = compte.get(v, 0) + 1
    return {"total": len(d), "controles": len(a_faire), "secondes": round(time.time() - t0), "compte": compte,
            "ennuis": [(u, res[u], d[u]) for u in d if res.get(u) and res[u]["verdict"] != "ok"], "tous": res, "affichage": vus}
