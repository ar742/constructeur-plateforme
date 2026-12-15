"""Le formulaire de départ : une petite page locale (rien ne sort de l'ordinateur) avec deux cases. Sert aussi à voir les sites."""
import html
import mimetypes
import secrets
import sys
import traceback
import urllib.parse
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from .donnees import ETAPES, OUTIL, PROJETS, Erreur, Projet, dire, liste_projets
from .assistant import ECRANS
from .suivi import nouveau

MESSAGES = {}       # {projet: message à montrer une fois sur l'écran suivant}
JETON = secrets.token_urlsafe(16)
CSS = """:root{--i:#1a1a2e;--p:#f5f0e8;--c:#fff;--a:#c8401a;--b:#d9d2c0;--m:#6b6358;--v:#3a7d44}
@media (prefers-color-scheme:dark){:root{--i:#ece7dc;--p:#15151d;--c:#1e1e28;--a:#ee7a4f;--b:#34333f;--m:#a49b8f;--v:#5fae83}}
*{box-sizing:border-box;margin:0}body{font:16px/1.55 'Segoe UI',system-ui,sans-serif;background:var(--p);color:var(--i);padding:2rem 1rem}
main{max-width:720px;margin:auto}h1{font:400 2rem/1.2 Georgia,serif;margin-bottom:.4rem}h1 em{color:var(--a)}h2{font-size:1.1rem;margin:0 0 .6rem}
p{margin:.5rem 0}.s{color:var(--m)}section{background:var(--c);border:1px solid var(--b);border-radius:10px;padding:1.2rem 1.4rem;margin-top:1.3rem}
label{display:block;font-weight:600;margin:.9rem 0 .25rem}textarea{width:100%;font:inherit;padding:.6rem .7rem;border:1px solid var(--b);border-radius:7px;background:var(--p);color:var(--i);min-height:4.2rem;resize:vertical}
button,.bt{font:inherit;font-weight:600;background:var(--a);color:#fff;border:0;border-radius:7px;padding:.6rem 1.2rem;cursor:pointer;margin-top:1rem;text-decoration:none;display:inline-block}
code{background:var(--p);border:1px solid var(--b);border-radius:5px;padding:.1rem .4rem;font:.92em Consolas,monospace;word-break:break-all}ol{padding-left:1.3rem}li{margin:.4rem 0}
.pr{display:flex;justify-content:space-between;gap:1rem;align-items:center;border-top:1px solid var(--b);padding:.6rem 0}.pr:first-of-type{border:0}.bts{display:flex;gap:.5rem;flex-wrap:wrap;justify-content:flex-end}.md{display:grid;gap:.5rem;margin-top:.4rem}.md label{display:flex;gap:.6rem;align-items:baseline;font-weight:400;margin:0;border:1px solid var(--b);border-radius:8px;padding:.6rem .8rem;cursor:pointer}.md label:has(input:checked){border-color:var(--a)}.pr .bt{margin:0;padding:.35rem .8rem;font-size:.9rem}.err{border-color:var(--a);color:var(--a)}
:focus-visible{outline:2px solid var(--a);outline-offset:2px}"""


def e(s):
    return html.escape(str(s), quote=True)


def gabarit(titre, corps):
    return ('<!DOCTYPE html><html lang="fr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>%s</title><style>%s</style></head><body><main>%s</main></body></html>'
            % (e(titre), CSS, corps)).encode("utf-8")


def exemples():
    d = OUTIL / "exemples"
    return sorted(x.name for x in d.iterdir() if (x / "donnees" / "site.json").exists()) if d.is_dir() else []


def accueil(msg="", dom="", ban=""):
    proj = ""
    for n in liste_projets():
        p = Projet(PROJETS / n)
        fait = sum(1 for k, _ in ETAPES if p.etat().get("etapes", {}).get(str(k), {}).get("etat") == "fait")
        voir = '<a class="bt" href="/site/%s/index.html">Voir le site</a>' % urllib.parse.quote(n) if (p.sortie / "index.html").exists() else ""
        suite = '<a class="bt" href="/p/%s/">Questionnaire</a>' % urllib.parse.quote(n)
        proj += '<div class="pr"><span><b>%s</b><br><span class="s">%s</span></span><span class="bts">%s%s</span></div>' % (e(n), "%d étapes faites sur %d" % (fait, len(ETAPES)) if fait else "%d liens, %d documents d'annales" % (len(p.table("ressources")), len(p.table("documents"))), suite, voir)
    ex = " ".join('<a class="bt" href="/exemple/%s">%s</a>' % (urllib.parse.quote(n), e(Projet(OUTIL / "exemples" / n).site()["nom"])) for n in exemples())
    return gabarit("Constructeur de plateforme", """<h1>Construire un <em>site de ressources et d'annales</em></h1>
<p class="s">Deux réponses suffisent : l'outil dresse l'état des lieux du domaine, propose matières, concours et sites, cherche et trie. Vos réponses restent sur cet ordinateur.</p>
<p class="s">Toutes les études conviennent — université, classe préparatoire, lycée, CAP, BTS, concours… — dès lors que des annales et des cours ou exercices sont publiés en accès libre.</p>%s%s
<section><form method="post" action="/nouveau"><input type="hidden" name="jeton" value="%s">
<label for="d">1. Domaine(s) d'études</label><textarea id="d" name="domaines" required placeholder="Ex. : Licence de droit — Prépa ECG — CAP boulanger">%s</textarea>
<label for="b">2. Examen(s), banque(s) ou type(s) de concours</label><textarea id="b" name="banques" placeholder="Ex. : CRFPA — BCE, Ecricome — CAP">%s</textarea>
<label>3. Qui cherche et classe ?</label><div class="md">
<label><input type="radio" name="mode" value="seul" checked><span><b>Moi-même, sans Claude</b> — gratuit : l'outil cherche et trie seul (une dizaine de minutes), je réponds à quelques questions</span></label>
<label><input type="radio" name="mode" value="claude"><span><b>Claude</b> — avec un abonnement payant : il cherche, lit, classe et rédige, je relis</span></label></div>
<button>Commencer</button></form></section>%s""" % (
        "<p><span class=\"s\">Sites d'exemple :</span> %s</p>" % ex if ex else "", '<section class="err">%s</section>' % e(msg) if msg else "", JETON, e(dom), e(ban), "<section><h2>Sites déjà commencés</h2>%s</section>" % proj if proj else ""))


def cree(p):
    return gabarit("C'est prêt", """<h1>C'est <em>prêt</em></h1><section><h2>Et maintenant</h2><ol>
<li>Ouvrir l'application <b>Claude</b>, onglet <b>Code</b>.</li>
<li>Choisir le dossier <code>%s</code> <button type="button" style="margin:0;padding:.15rem .6rem;font-size:.85rem" onclick="navigator.clipboard.writeText(this.previousElementSibling.textContent);this.textContent='copié'">copier</button></li>
<li>Écrire dans la conversation : <code>/plateforme %s</code></li></ol>
<p class="s">Claude propose alors le plan du site (programmes, banques, cadres), puis le construit étape par étape. Il s'arrête quand une décision vous revient. On peut interrompre à tout moment : la même commande reprend où l'on en était.</p></section>
<p><a class="bt" href="/">Retour</a></p>""" % (e(OUTIL), e(p.nom)))


class Serveur(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *a):
        pass

    def envoyer(self, corps, typ="text/html; charset=utf-8", code=200):
        self.send_response(code)
        self.send_header("Content-Type", typ)
        self.send_header("Content-Length", str(len(corps)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(corps)

    def permis(self):
        # seules les demandes venues de cet ordinateur, à cette adresse, sont acceptées
        return (self.headers.get("Host") or "").split(":")[0] in ("127.0.0.1", "localhost")

    def aller(self, adresse):
        self.send_response(303)
        self.send_header("Location", adresse)
        self.send_header("Content-Length", "0")
        self.end_headers()

    def questionnaire(self, nom, ecran, brut, poste):
        """Le mode sans Claude : /p/<projet>/<écran>"""
        from .assistant import Champs, Ecrans, traiter
        p, base = Projet(PROJETS / nom), "/p/%s/" % urllib.parse.quote(nom)
        if ecran == "voir":
            from .pages import Generateur
            try:
                Generateur(p).tout()
            except Erreur as x:
                MESSAGES[nom] = str(x)
                return self.aller(base + "plan")
            return self.aller("/site/%s/index.html" % urllib.parse.quote(nom))
        if not ecran:
            return self.aller(base + Ecrans(p).suivant())
        q = Champs(brut if poste else urllib.parse.urlsplit(self.path).query)
        try:
            if poste and not secrets.compare_digest(q.get("jeton", ""), JETON):
                MESSAGES[nom] = "La page avait expiré : recommencer."
                return self.aller(base + urllib.parse.quote(ecran))
            r = traiter(p, ecran, q, poste, MESSAGES.pop(nom, "") if not poste else "")
        except Erreur as x:
            return self.envoyer(gabarit("Erreur", '<section class="err">%s</section><p><a class="bt" href="/">Retour</a></p>' % e(x)), code=400)
        except Exception as x:       # défaut de l'outil : le dire plutôt que de laisser une page blanche
            traceback.print_exc()
            return self.envoyer(gabarit("Erreur", '<section class="err">L\'outil a rencontré un défaut : %s. Rien n\'est perdu ; revenir à la page précédente.</section><p><a class="bt" href="/">Retour</a></p>' % e("%s %s" % (type(x).__name__, x))), code=500)
        if r[0] == "aller":
            if r[2]:
                MESSAGES[nom] = r[2]
            return self.aller(base + r[1])
        self.envoyer(gabarit("%s — %s" % (dict(ECRANS).get(ecran, ecran), nom), r[1].replace("@@JETON@@", JETON)))

    def do_GET(self):
        if not self.permis():
            return self.envoyer(b"", code=403)
        ch = urllib.parse.unquote(urllib.parse.urlsplit(self.path).path)
        if ch == "/":
            return self.envoyer(accueil())
        if ch.startswith("/exemple/") and ch[9:] in exemples():
            from .pages import Generateur
            Generateur(Projet(OUTIL / "exemples" / ch[9:])).tout()
            self.send_response(302)
            self.send_header("Location", "/site/exemple:%s/index.html" % urllib.parse.quote(ch[9:]))
            self.send_header("Content-Length", "0")
            return self.end_headers()
        if ch.startswith("/p/"):
            nom, _, ecran = ch[3:].partition("/")
            if nom in liste_projets():
                return self.questionnaire(nom, ecran, "", False)
        if ch.startswith("/site/"):
            nom, _, reste = ch[6:].partition("/")
            racine = OUTIL / "exemples" if nom.startswith("exemple:") else PROJETS
            nom = nom.partition("exemple:")[2] or nom
            if nom in (exemples() if racine != PROJETS else liste_projets()):
                base = (racine / nom / "site").resolve()
                f = (base / (reste or "index.html")).resolve()
                if f.is_dir():
                    f = f / "index.html"
                if base in f.parents and f.is_file():
                    typ = mimetypes.guess_type(f.name)[0] or "application/octet-stream"
                    if f.suffix == ".js":
                        typ = "text/javascript"
                    if typ.startswith("text/") or f.suffix in (".svg", ".xml"):
                        typ += "; charset=utf-8"
                    return self.envoyer(f.read_bytes(), typ)
        self.envoyer(gabarit("Introuvable", "<h1>Page introuvable</h1>"), code=404)

    def do_POST(self):
        if not self.permis():
            return self.envoyer(b"", code=403)
        brut = self.rfile.read(min(int(self.headers.get("Content-Length") or 0), 2000000)).decode("utf-8", "replace")
        ch = urllib.parse.unquote(urllib.parse.urlsplit(self.path).path)
        if ch.startswith("/p/"):
            nom, _, ecran = ch[3:].partition("/")
            if nom in liste_projets():
                return self.questionnaire(nom, ecran, brut, True)
        if ch != "/nouveau":
            return self.envoyer(b"", code=404)
        q = urllib.parse.parse_qs(brut)
        dom, ban = (q.get(k, [""])[0] for k in ("domaines", "banques"))
        if not secrets.compare_digest(q.get("jeton", [""])[0], JETON):
            return self.envoyer(accueil("La page avait expiré : recommencer.", dom, ban))
        try:
            p = nouveau(dom, ban)
        except Erreur as x:
            return self.envoyer(accueil(str(x), dom, ban))
        dire("Projet créé : projets/%s" % p.nom)
        if q.get("mode", [""])[0] == "seul":
            return self.aller("/p/%s/domaine" % urllib.parse.quote(p.nom))
        self.envoyer(cree(p))


class Service(ThreadingHTTPServer):
    request_queue_size = 64      # un navigateur ouvre plusieurs connexions à la fois
    daemon_threads = True

    def handle_error(self, request, client_address):
        if not isinstance(sys.exc_info()[1], ConnectionError):      # page fermée avant la fin : sans conséquence
            super().handle_error(request, client_address)


def lancer(port=8790, ouvrir=True, chemin="/"):
    for k in range(port, port + 20):
        try:
            s = Service(("127.0.0.1", k), Serveur)
            break
        except OSError:
            continue
    else:
        raise Erreur("Aucun port libre pour ouvrir la page locale.")
    adr = "http://127.0.0.1:%d%s" % (k, chemin)
    dire("Page ouverte : %s\nFermer cette fenêtre (ou Ctrl+C) pour arrêter." % adr)
    if ouvrir:
        webbrowser.open(adr)
    try:
        s.serve_forever()
    except KeyboardInterrupt:
        pass
