"""Briques d'affichage : cadre de page (menu, en-tête, pied), texte Markdown, icônes."""
import html
import re


def e(s):
    return html.escape(str(s if s is not None else ""), quote=True)


# ── Icônes de l'accueil : une vignette par domaine d'études ──
ICONES = {
    "balance": '<path class="il-k" d="M33 14v38M22 52h22M16 22h34M16 22l-7 16h14zM50 22l-7 16h14z"/>',
    "courbe": '<path class="il-k" d="M12 12v42h42M18 44l10-12 8 7 14-20"/>',
    "globe": '<circle class="il-k" cx="33" cy="33" r="20"/><ellipse class="il-k" cx="33" cy="33" rx="9" ry="20"/><path class="il-k" d="M13 33h40"/>',
    "livre": '<path class="il-k" d="M33 20c-6-5-14-5-20-3v32c6-2 14-2 20 3 6-5 14-5 20-3V17c-6-2-14-2-20 3zM33 20v32"/>',
    "colonne": '<path class="il-k" d="M13 24l20-11 20 11zM18 24v22M28 24v22M38 24v22M48 24v22M13 52h40M15 46h36"/>',
    "bulle": '<path class="il-k" d="M14 16h38v26H32l-10 9v-9h-8z"/><circle class="il-p" cx="24" cy="29" r="2.4"/><circle class="il-p" cx="33" cy="29" r="2.4"/><circle class="il-p" cx="42" cy="29" r="2.4"/>',
    "plume": '<path class="il-k" d="M14 53c6-22 18-36 38-40-2 18-14 30-30 30M20 46l18-18"/>',
    "cloche": '<path class="il-k" d="M9 50h48M11 50c12-1 13-31 22-31s10 30 22 31"/>',
    "atome": '<ellipse class="il-k" cx="33" cy="33" rx="21" ry="8"/><ellipse class="il-k" cx="33" cy="33" rx="21" ry="8" transform="rotate(60 33 33)"/><ellipse class="il-k" cx="33" cy="33" rx="21" ry="8" transform="rotate(-60 33 33)"/><circle class="il-p" cx="33" cy="33" r="4"/>',
    "hexagone": '<polygon class="il-k" points="33,15 48.6,24 48.6,42 33,51 17.4,42 17.4,24"/><circle class="il-k" cx="33" cy="33" r="9.5"/>',
    "arbre": '<path class="il-k" d="M33 15L21 32l-7 18M21 32l6 18M33 15l12 17-6 18M45 32l7 18"/><circle class="il-p" cx="33" cy="15" r="4"/><circle class="il-p" cx="21" cy="32" r="4"/><circle class="il-p" cx="45" cy="32" r="4"/>',
    "croix": '<path class="il-k" d="M26 13h14v13h13v14H40v13H26V40H13V26h13z"/>',
    "tete": '<path class="il-k" d="M44 53V42c5-4 6-9 6-13 0-9-7-16-17-16s-16 7-16 15l-5 10h6v7c0 3 2 4 5 4h3v4"/><path class="il-k" d="M27 29c0-9 13-9 13 0 0 5-6 5-6 9"/>',
    "toque": '<path class="il-k" d="M21 36c-9-1-11-14-1-16 2-8 24-8 26 0 10 2 8 15-1 16v15H21zM21 44h24"/>',
    "outil": '<path class="il-k" d="M14 20h24v10H14zM26 30v22M38 22l10-6v18l-10-6"/>',
    "ciseaux": '<circle class="il-k" cx="20" cy="47" r="6"/><circle class="il-k" cx="46" cy="47" r="6"/><path class="il-k" d="M23 42L44 13M43 42L22 13"/>',
    "fleur": '<circle class="il-p" cx="33" cy="25" r="4"/><circle class="il-k" cx="33" cy="16" r="5"/><circle class="il-k" cx="42" cy="22" r="5"/><circle class="il-k" cx="39" cy="33" r="5"/><circle class="il-k" cx="27" cy="33" r="5"/><circle class="il-k" cx="24" cy="22" r="5"/><path class="il-k" d="M33 38v17M33 49c4-6 9-7 13-7"/>',
    "ancre": '<circle class="il-k" cx="33" cy="17" r="5"/><path class="il-k" d="M33 22v31M24 29h18M14 38c2 10 10 15 19 15s17-5 19-15M14 38l-3 6M14 38l6 4M52 38l3 6M52 38l-6 4"/>',
    "maison": '<path class="il-k" d="M11 33l22-19 22 19M17 29v24h32V29M28 53V39h10v14"/>',
    "voiture": '<path class="il-k" d="M11 43V33l6-2 6-11h19l8 11 5 2v10zM19 31h28"/><circle class="il-k" cx="21" cy="44" r="5"/><circle class="il-k" cx="45" cy="44" r="5"/>',
    "panier": '<path class="il-k" d="M12 27h42l-5 25H17zM22 27l7-13M44 27l-7-13M26 34v11M33 34v11M40 34v11"/>',
    "eclair": '<polygon class="il-k" points="37,11 18,37 31,37 28,55 48,28 35,28"/>',
    "goutte": '<path class="il-k" d="M33 12c9 12 15 19 15 27a15 15 0 0 1-30 0c0-8 6-15 15-27zM25 40a8 8 0 0 0 8 8"/>',
    "route": '<path class="il-k" d="M25 12L12 54M41 12l13 42M33 14v7M33 28v8M33 43v10"/>',
    "flocon": '<path class="il-k" d="M33 11v44M14 22l38 22M14 44l38-22M28 15l5 5 5-5M28 51l5-5 5 5"/>',
    "etoile": '<polygon class="il-k" points="33,12 39,27 55,28 43,38 47,54 33,45 19,54 23,38 11,28 27,27"/>',
}
TEINTES = ["var(--accent)", "var(--bq-petrole)", "var(--gold)", "var(--bq-violet)", "var(--green)", "var(--bq-bleu)", "var(--bq-rose)", "var(--bq-brun)"]


def vignettes(domaines):
    s, vues = "", {}
    for d in domaines if len(domaines) > 8 else []:      # beaucoup de matières : huit dessins différents, pris d'un bout à l'autre de la liste
        vues.setdefault(d.get("icone", ""), d)
    if len(vues) > 8:
        L = list(vues.values())
        domaines = [L[i * (len(L) - 1) // 7] for i in range(8)]
    for i, d in enumerate(domaines[:8]):
        s += ('<svg viewBox="0 0 66 66" focusable="false"><rect width="66" height="66" rx="14" style="fill:%s"/>%s</svg>'
              % (TEINTES[i % len(TEINTES)], ICONES.get(d.get("icone", ""), ICONES["livre"])))
    return '<div class="hero-illus" aria-hidden="true">%s</div>' % s if s else ""


# ── Markdown réduit : titres, paragraphes, listes, tableaux, liens, gras, italique ──
def _inl(t, base):
    t = html.escape(t, quote=False)
    t = re.sub(r"`([^`]+)`", r"<code>\1</code>", t)

    def lien(m):
        lib, u = m.group(1), m.group(2)
        ext = u.startswith("http")
        if not ext and not u.startswith("#") and not u.startswith("mailto:"):
            u = base + u
        return '<a href="%s"%s>%s</a>' % (html.escape(u, quote=True).replace("&amp;amp;", "&amp;"), ' target="_blank" rel="noopener"' if ext else "", lib)
    t = re.sub(r"\[([^\]]+)\]\(([^)\s]+)\)", lien, t)
    t = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", t)
    t = re.sub(r"(?<![\w*])\*([^*\n]+)\*(?![\w*])", r"<em>\1</em>", t)
    return t


def markdown(texte, base="", extraits=None):
    """Rend le texte en une suite de cadres : un cadre par titre « ## ». {{nom}} seul sur une ligne insère extraits[nom]."""
    extraits = extraits or {}
    sections, cour, i = [], [], 0
    L = texte.split("\n")
    out = cour

    def vider_par(p):
        if p:
            out.append("<p>%s</p>" % _inl(" ".join(p), base))
            del p[:]
    par = []
    while i < len(L):
        x = L[i].rstrip()
        s = x.strip()
        m = re.fullmatch(r"\{\{(\w+)\}\}", s)
        if m:
            vider_par(par)
            out.append(extraits.get(m.group(1), ""))
        elif s.startswith("## "):
            vider_par(par)
            if out:
                sections.append(out)
            out = ["<h2>%s</h2>" % _inl(s[3:], base)]
        elif s.startswith("### "):
            vider_par(par)
            out.append("<h3>%s</h3>" % _inl(s[4:], base))
        elif s.startswith("# "):
            pass
        elif re.match(r"[-*] ", s) or re.match(r"\d+[.)] ", s):
            vider_par(par)
            ol = not re.match(r"[-*] ", s)
            it = []
            while i < len(L) and (re.match(r"[-*] |\d+[.)] ", L[i].strip()) or (it and L[i].startswith("  ") and L[i].strip())):
                y = L[i].strip()
                if re.match(r"[-*] |\d+[.)] ", y):
                    it.append(re.sub(r"^([-*]|\d+[.)]) ", "", y))
                else:
                    it[-1] += " " + y
                i += 1
            t = "ol" if ol else "ul"
            out.append("<%s>%s</%s>" % (t, "".join("<li>%s</li>" % _inl(y, base) for y in it), t))
            continue
        elif s.startswith("|") and i + 1 < len(L) and re.match(r"^\|[\s:|-]+\|$", L[i + 1].strip()):
            vider_par(par)

            def cases(y):
                return [c.strip() for c in y.strip().strip("|").split("|")]
            tete = cases(s)
            i += 2
            lig = []
            while i < len(L) and L[i].strip().startswith("|"):
                lig.append(cases(L[i]))
                i += 1
            out.append('<div class="tw"><table class="ann-table"><thead><tr>%s</tr></thead><tbody>%s</tbody></table></div>' % (
                "".join('<th scope="col">%s</th>' % _inl(c, base) for c in tete),
                "".join("<tr>%s</tr>" % "".join(
                    ('<th scope="row">%s</th>' % _inl(c, base)) if j == 0 else '<td data-l="%s">%s</td>' % (e(tete[j] if j < len(tete) else ""), _inl(c, base))
                    for j, c in enumerate(r)) for r in lig)))
            continue
        elif not s:
            vider_par(par)
        else:
            par.append(s)
        i += 1
    vider_par(par)
    if out:
        sections.append(out)
    return "".join('<section class="ens-panel texte">%s</section>\n' % "".join(x) for x in sections)


def md_fichier(texte):
    """Sépare les lignes d'en-tête « clé: valeur » (avant la première ligne vide) du corps."""
    tete, corps = {}, texte
    m = re.match(r"((?:[a-zà-ÿ_]+ *:.*\n)+)\n?", texte, re.I)
    if m:
        for x in m.group(1).strip().split("\n"):
            k, v = x.split(":", 1)
            tete[k.strip().lower()] = v.strip()
        corps = texte[m.end():]
    return tete, corps


POLICES = ('<link rel="preconnect" href="https://fonts.googleapis.com" /><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin />'
           '<link href="https://fonts.googleapis.com/css2?family=DM+Serif+Display:ital@0;1&amp;family=DM+Sans:wght@300;400;500;600&amp;display=swap" rel="stylesheet" />')
THEME = "<script>try{var t=localStorage.getItem('theme');if(t)document.documentElement.setAttribute('data-theme',t);}catch(e){}</script>"


def page(site, chemin, titre, corps, desc="", menu=None, classe="page", surtitre="", h1="", chapeau="", avant="", scripts="", pied=True, tete=""):
    """Page complète. `chemin` : adresse relative dans le site (ex. « chapitres/x.html »), qui fixe le préfixe ../"""
    base = "../" * chemin.count("/")
    adr = (site.get("adresse") or "").rstrip("/")
    nav = ['<span class="nav-label">%s</span>' % e(site["nom"]),
           '<button id="themeBtn" class="theme-btn" type="button" onclick="basculerTheme()" title="Basculer clair / sombre" aria-label="Basculer clair / sombre">☾</button>']
    for lib, cible, info in menu or []:
        if cible is None:
            nav.append('<span class="nav-ici" aria-current="page">%s</span>' % e(lib))
        else:
            nav.append('<a href="%s"%s>%s</a>' % (e(base + cible), ' title="%s"' % e(info) if info else "", e(lib)))
    nav_h = nav[0] + nav[1] + "".join('<span class="sep">·</span>' + x for x in nav[2:])
    hero = ""
    if h1:
        hero = '<header class="hero">%s<h1>%s</h1>%s</header>\n' % (
            '<div class="hero-eyebrow">%s</div>' % surtitre if surtitre else "", h1,
            '<p class="hero-sub">%s</p>' % chapeau if chapeau else "")
    pied_h = ""
    if pied:
        pied_h = '<footer><span class="footer-brand">%s</span><p>%s</p></footer>\n' % (
            e(site["nom"]), e(" — ".join(x for x in (site.get("editeur", ""), "Édition %s" % site["annee"] if site.get("annee") else "") if x)))
    v = site.get("_v", "1")
    return """<!DOCTYPE html>
<html lang="fr">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<meta name="color-scheme" content="light dark" />
<title>%s</title>
%s%s%s<link rel="icon" href="%sfavicon.svg" type="image/svg+xml" />
%s<link rel="stylesheet" href="%scss/plateforme.css?v=%s" />
%s%s<script src="%sjs/theme.js?v=%s" defer></script>
</head>
<body%s>
<nav>%s</nav>
%s%s%s
%s%s</body>
</html>
""" % (e(titre),
       '<meta name="description" content="%s" />\n' % e(desc[:300]) if desc else "",
       '<link rel="canonical" href="%s/%s" />\n' % (e(adr), e("" if chemin == "index.html" else chemin)) if adr else "",
       '<meta property="og:title" content="%s" /><meta property="og:site_name" content="%s" /><meta property="og:locale" content="fr_FR" />\n' % (e(titre), e(site["nom"])),
       base, POLICES + "\n" if site.get("polices") == "google" else "", base, v, tete, THEME + "\n", base, v,
       ' class="%s"' % classe if classe else "", nav_h, avant, hero, corps, pied_h,
       scripts or "<script>document.documentElement.classList.add('pret');</script>\n")
