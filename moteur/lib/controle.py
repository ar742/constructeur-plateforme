"""Contrôle du site engendré, page par page : menus, liens internes, repères, titres, taille."""
import re
import urllib.parse


def controler(projet):
    """→ (erreurs, alertes, chiffres)"""
    so = projet.sortie
    err, ale = [], []
    fichiers = {f.relative_to(so).as_posix(): f for f in so.rglob("*") if f.is_file()}
    pages = {n: f.read_text(encoding="utf-8") for n, f in fichiers.items() if n.endswith(".html")}
    ids = {n: set(re.findall(r'\bid="([^"]+)"', t)) for n, t in pages.items()}
    progs = projet.programmes()
    chaps = {c["id"] for p in progs.values() for c in p["chapitres"]}
    eps = {o["id"] for o in projet.table("epreuves")}
    nb_int = nb_ext = 0
    titres = {}
    site = projet.site()

    def absolu(n, chemin):
        dos = n.rsplit("/", 1)[0] + "/" if "/" in n else ""
        return urllib.parse.urlsplit(urllib.parse.urljoin("http://x/" + dos, urllib.parse.unquote(chemin))).path[1:]
    for n, t in sorted(pages.items()):
        sans = re.sub(r"<script\b.*?</script>", "", t, flags=re.S)
        m = re.search(r"<title>(.*?)</title>", t, re.S)
        if not m:
            err.append("%s : pas de titre" % n)
        else:
            titres.setdefault(m.group(1), []).append(n)
        if n != "404.html" and 'name="description"' not in t:
            ale.append("%s : pas de description" % n)
        nav = t[t.find("<nav>"):t.find("</nav>")] if "<nav>" in t else ""
        if site["nom"] not in nav.replace("&amp;", "&").replace("&#x27;", "'"):
            err.append("%s : menu absent ou sans le nom du site" % n)
        for a in re.findall(r"<a\b([^>]*)>", sans):
            h = re.search(r'href="([^"]*)"', a)
            if not h:
                if "id=" not in a:
                    err.append("%s : lien sans adresse" % n)
                continue
            u = h.group(1).replace("&amp;", "&")
            if u.startswith("http://"):
                err.append("%s : lien en http — %s" % (n, u))
            elif u.startswith("https://"):
                nb_ext += 1
                if 'target="_blank"' not in a or "noopener" not in a:
                    err.append("%s : lien externe sans nouvel onglet — %s" % (n, u))
            elif not u.startswith("mailto:"):
                nb_int += 1
                if 'target="_blank"' in a:
                    err.append("%s : lien interne dans un nouvel onglet — %s" % (n, u))
                p = urllib.parse.urlsplit(u)
                cible = absolu(n, p.path) if p.path else n
                if cible.endswith("/") or not cible:
                    cible += "index.html"
                if cible not in fichiers:
                    err.append("%s : lien interne mort — %s" % (n, u))
                    continue
                if p.fragment and p.fragment not in ids.get(cible, ()):
                    err.append("%s : repère absent — %s" % (n, u))
                q = dict(urllib.parse.parse_qsl(p.query))
                if cible in ("notions.html", "annales.html"):
                    if q.get("c") and q["c"] not in chaps:
                        err.append("%s : chapitre inconnu — %s" % (n, u))
                    if q.get("e") and q["e"] not in eps:
                        err.append("%s : épreuve inconnue — %s" % (n, u))
        if re.search(r"gtag\(|googletagmanager|google-analytics|matomo|hotjar", t):
            err.append("%s : mesure d'audience" % n)
        for r in re.findall(r'(?:src|href)="((?:\.\./)*(?:css|js|donnees)/[^"?]+)', t):
            if absolu(n, r) not in fichiers:
                err.append("%s : fichier absent — %s" % (n, r))
    for t, L in titres.items():
        if len(L) > 1:
            ale.append("même titre sur %d pages (%s) : %s" % (len(L), ", ".join(L[:3]), t))
    for n, f in fichiers.items():
        if f.stat().st_size > 2000000:
            ale.append("fichier lourd : %s (%.1f Mo)" % (n, f.stat().st_size / 1e6))
        if not re.fullmatch(r"[a-z0-9/._-]+", n):
            ale.append("nom de fichier à simplifier : %s" % n)
    octets = sum(f.stat().st_size for f in fichiers.values())
    lourde = max(((len(t.encode()), n) for n, t in pages.items()), default=(0, ""))
    return err, ale, {"pages": len(pages), "fichiers": len(fichiers), "liens internes": nb_int, "liens externes écrits dans les pages": nb_ext,
                      "taille": "%.2f Mo" % (octets / 1e6), "page la plus lourde": "%s (%d Ko)" % (lourde[1], lourde[0] // 1024)}
