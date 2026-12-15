"""Lire un document du Web pour le classer par son CONTENU : texte d'un PDF page par page, ou texte et liens d'une page."""
import hashlib
import html.parser
import re
import shutil
import subprocess
import time
import urllib.parse
from pathlib import Path

from .donnees import PROJETS, Erreur
from .liens import ouvrir, ouvrir_curl

VAGUE = re.compile(r"(t[ée]l[ée]charger?|pdf|ici|voir|lire|consulter|ouvrir|lien|le document|le sujet|le rapport|fichier|sujet|rapport|corrig[ée]|20\d\d( \([^)]*\))?|cliquez ici|en savoir plus)?( le| la| ce| cette)?( pdf| document| fichier| sujet| rapport| corrig[ée]| suite)?\W*$", re.I)
CACHE = PROJETS / ".cache"


def menage(jours=20, maximum=60e6):
    """Allège le dossier des documents lus : les plus anciens d'abord."""
    L = sorted((x for x in CACHE.glob("*") if x.is_file()), key=lambda x: -x.stat().st_mtime) if CACHE.is_dir() else []
    total, vieux = 0, time.time() - jours * 86400
    for x in L:
        total += x.stat().st_size
        if total > maximum or x.stat().st_mtime < vieux:
            x.unlink(missing_ok=True)


def telecharger(url, frais=0):
    """→ (chemin local, type) ; gardé dans projets/.cache, jamais publié. frais : âge admis d'une page du Web, en heures (0 : tout)."""
    u = url.split("#", 1)[0]
    f = CACHE / hashlib.sha1(u.encode()).hexdigest()[:16]
    for ext in (".pdf", ".html", ".bin"):
        x = f.with_suffix(ext)
        if x.exists() and not (frais and ext == ".html" and time.time() - x.stat().st_mtime > frais * 3600):
            return x, ext[1:]
    code, t, final, corps = ouvrir(u, "GET", None, 60)
    if code not in (200, 206):
        code, t, final, corps = ouvrir_curl(u, 60000000)
    if code not in (200, 206) or not corps:
        raise Erreur("Document illisible (%s) : %s" % (code or t.get("erreur", "pas de réponse"), url))
    ext = ".pdf" if corps[:5] == b"%PDF-" else ".html" if b"<" in corps[:300] else ".bin"
    CACHE.mkdir(parents=True, exist_ok=True)
    f.with_suffix(ext).write_bytes(corps)
    if "attachment" in str(t.get("content-disposition", "")).lower():
        f.with_suffix(".att").write_bytes(b"1")
    return f.with_suffix(ext), ext[1:]


def force(url):
    """Vrai si le site impose le téléchargement de ce document déjà lu : il ne sera pas servi."""
    return (CACHE / (hashlib.sha1(url.split("#", 1)[0].encode()).hexdigest()[:16] + ".att")).exists()


def pdftotext():
    x = shutil.which("pdftotext")
    if x:
        return x
    for c in (r"C:\Program Files\Git\mingw64\bin\pdftotext.exe", r"C:\Program Files\Git\ucrt64\bin\pdftotext.exe", "/usr/bin/pdftotext", "/opt/homebrew/bin/pdftotext"):
        if Path(c).exists():
            return c
    return None


def pages_pdf(chemin):
    x = pdftotext()
    if not x:
        from .pdf import pages
        return pages(chemin)
    p = subprocess.run([x, "-layout", "-enc", "UTF-8", str(chemin), "-"], capture_output=True, timeout=120)
    t = p.stdout.decode("utf-8", "replace")
    if not t and p.returncode:
        raise Erreur("PDF illisible : " + p.stderr.decode("utf-8", "replace")[:120])
    L = t.split("\f")
    return L[:-1] if len(L) > 1 and not L[-1].strip() else L


def propre(u):
    """Adresse nettoyée : espaces codés, réglages d'affichage d'un PDF dans une fenêtre ôtés."""
    return re.sub(r"(\.pdf)\?(width|height|iframe)=.*$", r"\1", u.replace(" ", "%20"), flags=re.I)


class _Page(html.parser.HTMLParser):
    BLOCS = ("p", "div", "li", "br", "tr", "h1", "h2", "h3", "h4", "section", "td")

    def __init__(self, base):
        super().__init__()
        self.base, self.txt, self.liens, self.hors, self.cour, self.fin, self.avant, self.ligne, self.case = base, [], [], 0, None, 0, "", 0, 0

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag in ("script", "style", "noscript", "svg"):
            self.hors += 1
        elif tag == "base" and a.get("href"):
            self.base = urllib.parse.urljoin(self.base, a["href"])
        elif tag == "a" and a.get("href"):
            try:
                self.cour = [urllib.parse.urljoin(self.base, a["href"].strip()), ""]
            except ValueError:
                self.cour = None
        elif tag in ("iframe", "embed", "object"):
            s = a.get("src") or a.get("data")
            if s:
                self.liens.append([urllib.parse.urljoin(self.base, s), "(document intégré)"])
        if tag in self.BLOCS:
            self.txt.append("\n")
            if tag == "tr":
                self.ligne, self.case = len(self.txt), 0
            if tag == "td":
                self.case = 1
            elif tag not in ("br", "p") and not self.case:
                self.avant = ""

    def handle_endtag(self, tag):
        if tag == "table":
            self.case, self.avant = 0, ""
        if tag in ("script", "style", "noscript", "svg"):
            self.hors = max(0, self.hors - 1)
        elif tag == "a" and self.cour:
            lib = " ".join(self.cour[1].split())
            if VAGUE.match(lib):        # « Télécharger » : ce qui précède dit de quoi il s'agit
                def texte(debut):
                    t = "".join(self.txt[debut:])
                    t, proche = re.sub(r"\$[^$]{0,40}\$", " ", t.replace(self.cour[1], " ") if self.cour[1] else t), ""
                    for li in reversed(t.split("\n")):      # les lignes les plus proches du lien, pas le paragraphe d'avant
                        li = " ".join(li.split())
                        if re.search(r"\w{3}", proche) and len(proche) + len(li) > 80:
                            break
                        proche = (li + " " + proche).strip()
                    t = proche[-110:]
                    return t if re.search(r"\w{3}", t) and not VAGUE.match(t) else ""
                # la ligne du tableau d'abord ; icônes d'une même ligne (« sujet », puis « corrigé ») : même texte ; sinon ce qui précède
                self.avant = avant = texte(max(self.fin, self.ligne)) or self.avant or texte(self.fin)
                lib = " — ".join(x for x in (avant, lib) if x)
            self.liens.append([propre(self.cour[0]), lib])
            self.fin = len(self.txt)
            self.cour = None

    def handle_data(self, d):
        if not self.hors:
            d = re.sub("[\ufeff\u200b\u00ad]", "", d)
            self.txt.append(d)
            if self.cour:
                self.cour[1] += d


def decoder(brut):
    """Texte d'une page, quel que soit son codage (déclaré, sinon UTF-8, sinon Windows)."""
    m = re.search(rb"charset=[\"']?([\w-]+)", brut[:3000])
    for code in ([m.group(1).decode()] if m else []) + ["utf-8", "cp1252"]:
        try:
            return brut.decode(code)
        except (LookupError, UnicodeDecodeError):
            continue
    return brut.decode("utf-8", "replace")


def page_html(chemin, url):
    p = _Page(url)
    p.feed(decoder(Path(chemin).read_bytes()))
    texte = re.sub(r"[ \t\u00a0]+", " ", "".join(p.txt))
    return re.sub(r"\s*\n\s*", "\n", texte).strip(), p.liens


def lire(url, chercher=None, pages=None, liens=None, longueur=6000):
    """Texte à afficher pour une adresse. chercher : motif ; pages : « 2-5 » ; liens : motif de liens à lister."""
    f, t = telecharger(url)
    out = []
    if t == "pdf":
        L = pages_pdf(f)
        out.append("PDF de %d page(s), %d Ko" % (len(L), f.stat().st_size // 1024))
        if not any(x.strip() for x in L):
            return out[0] + "\nAucun texte : document numérisé en image. Fichier local à ouvrir : %s" % f
        if re.search(r"^\s*(copie de|élève|nom et prénom)\s*:\s*\w+ \w+", "\n".join(L[:2]), re.I | re.M):
            out.append("ATTENTION : un nom d'élève semble figurer dans ce document ; ne pas le servir.")
        if chercher:
            rx = re.compile(chercher, re.I)
            for i, x in enumerate(L, 1):
                for li in x.split("\n"):
                    if rx.search(li):
                        out.append("  #page=%d : %s" % (i, " ".join(li.split())[:160]))
            return "\n".join(out[:80])
        a, b = 1, len(L)
        if pages:
            m = re.match(r"(\d+)(?:-(\d+))?$", pages)
            if not m:
                raise Erreur("--pages : écrire 3 ou 2-5")
            a, b = int(m.group(1)), int(m.group(2) or m.group(1))
        reste = longueur
        for i in range(a, min(b, len(L)) + 1):
            x = re.sub(r"[ \t]{2,}", "  ", L[i - 1]).strip()
            x = re.sub(r"\n\s*\n+", "\n", x)
            if reste <= 0:
                out.append("… (suite : pages %d-%d)" % (i, b))
                break
            out.append("--- page %d ---\n%s" % (i, x[:reste]))
            reste -= len(x)
        return "\n".join(out)
    texte, L = page_html(f, url)
    if chercher:
        rx = re.compile(chercher, re.I)
        out += [x[:200] for x in texte.split("\n") if rx.search(x)][:60]
    if liens is not None:
        rx, vus = re.compile(liens or ".", re.I), set()
        for u, lib in L:
            if u not in vus and (rx.search(u) or rx.search(lib)):
                vus.add(u)
                out.append("%s\t%s" % (u, lib[:90]))
    if not chercher and liens is None:
        out.append(texte[:longueur])
    return "\n".join(out) or "(rien trouvé)"
