"""Constructeur de plateforme : engendre un site de ressources et d'annales à partir de données simples.

  py -3 -X utf8 moteur/plateforme.py <commande> [projet] [options]

Sans intelligence artificielle. La recherche et le classement des documents se font soit par le questionnaire
(commande « formulaire » : l'outil explore et propose, l'utilisateur valide), soit par Claude Code
(.claude/skills/plateforme), qui se sert de ces commandes.
"""
import argparse
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.dont_write_bytecode = True

from lib.donnees import ETAPES, TABLES, Erreur, dire, lire_tsv, liste_projets, trouver  # noqa: E402


def lister(titre, L, n=40):
    if L:
        dire("%s (%d)" % (titre, len(L)))
        for x in L[:n]:
            dire("  - " + x)
        if len(L) > n:
            dire("  … et %d autres" % (len(L) - n))


def chiffres(d):
    for k, v in d.items():
        dire("  %-40s %s" % (k, v))


def c_formulaire(a):
    from lib.formulaire import lancer
    lancer(a.port, not a.sans_navigateur)


def c_servir(a):
    from lib.formulaire import lancer
    p = trouver(a.projet)
    lancer(a.port, not a.sans_navigateur, "/site/%s/index.html" % p.nom)


def c_nouveau(a):
    from lib.suivi import nouveau
    p = nouveau(a.domaines, a.banques, a.nom)
    dire("Projet créé : projets/%s" % p.nom)


def c_etat(a):
    from lib.suivi import montrer
    if not a.projet and len(liste_projets()) != 1:
        dire("Projets : %s" % (", ".join(liste_projets()) or "aucun"))
        return
    montrer(trouver(a.projet))


def c_etape(a):
    from lib.suivi import etape, montrer
    p = trouver(a.projet)
    etape(p, a.numero, a.etat, a.note)
    montrer(p)


def c_ajouter(a):
    from lib.regles import url_interdite
    p = trouver(a.projet)
    if a.table not in TABLES:
        raise Erreur("Tables : " + ", ".join(TABLES))
    L = lire_tsv(a.fichier, TABLES[a.table])
    if not L:
        raise Erreur("Aucune ligne lue dans %s" % a.fichier)
    bons, refus = [], []
    for o in L:
        r = url_interdite(o["url"]) if "url" in o and a.table != "ecartes" and (o["url"] or a.table in ("ressources", "documents", "sources")) else None
        (refus.append("%s — %s" % (r, o["url"])) if r else bons.append(o))
    n, c = p.ajouter(a.table, bons)
    dire("%s : %d ajoutée(s), %d complétée(s), %d déjà là, %d refusée(s)" % (a.table, n, c, len(bons) - n - c, len(refus)))
    lister("Refusées", refus)


def c_verifier(a):
    from lib.regles import verifier
    err, ale, ch = verifier(trouver(a.projet))
    lister("ERREURS", err)
    lister("Alertes", ale)
    chiffres(ch)
    return 1 if err else 0


def c_generer(a):
    from lib.pages import Generateur
    t = time.time()
    r = Generateur(trouver(a.projet)).tout()
    dire("Site engendré en %.1f s : %d pages, %d fichiers (%d récrits), %.2f Mo" % (time.time() - t, r["pages"], r["fichiers"], r["ecrites"], r["octets"] / 1e6))
    lister("ATTENTION, pages qui existaient et n'existent plus", sorted(set(r["retirees"]) | set(r["manquantes"])))


def c_controler(a):
    from lib.controle import controler
    err, ale, ch = controler(trouver(a.projet))
    lister("ERREURS", err)
    lister("Alertes", ale)
    chiffres(ch)
    return 1 if err else 0


def montrer_liens(r):
    dire("%d adresses, %d contrôlées en %d s : %s" % (r["total"], r["controles"], r["secondes"], ", ".join("%s %d" % x for x in sorted(r["compte"].items()))))
    if r["affichage"] is not None:
        dire("  s'affichent à côté de la page : %d ; les autres, dans un nouvel onglet" % r["affichage"])
    for u, x, ou in r["ennuis"]:
        dire("  %-14s %s%s   [%s]" % (x["verdict"], u, " → " + x["final"] if x.get("final") and x["verdict"] in ("http", "connexion", "page") else "", ", ".join(ou[:3]) + (" " + str(x.get("code") or x.get("erreur", "")))))


def c_liens(a):
    from lib.liens import controler
    if a.url:
        r = controler(None, urls=a.url)
        for u, x in r["tous"].items():
            dire("%-14s %s  %s %s%s" % (x["verdict"], u, x.get("code") if x["verdict"] != "ok" else x.get("type", ""), x.get("titre", "") or x.get("erreur", ""), "  [nouvel onglet]" if x.get("cadre") == "non" else ""))
        return
    if a.fichier:
        urls = [x.strip() for x in Path(a.fichier).read_text(encoding="utf-8-sig").split("\n") if x.strip().startswith("https://")]
        r = controler(None, urls=urls)
        for u, x in r["tous"].items():
            dire("%s\t%s\t%s\t%s" % (x["verdict"], u, x.get("type", ""), x.get("titre", "") or x.get("erreur", "")))
        return
    montrer_liens(controler(trouver(a.projet), tout=a.tout))


def c_lire(a):
    from lib.lire import lire
    for u in a.url:
        if len(a.url) > 1:
            dire("\n===== %s" % u)
        try:
            dire(lire(u, a.chercher, a.pages, a.liens, a.longueur))
        except Erreur as x:
            dire(str(x))


def c_manques(a):
    from lib.suivi import manques
    dire(manques(trouver(a.projet)))


def c_courriels(a):
    from lib.suivi import courriels
    n, d = courriels(trouver(a.projet))
    dire("%d modèles de courriel écrits dans %s (rien n'est envoyé)" % (n, d))


def c_hebdo(a):
    from lib.suivi import hebdo
    p = trouver(a.projet)
    f, L, neuf, err = hebdo(p)
    montrer_liens(L)
    dire("Rapport : %s" % f)
    dire("Pour lancer ce contrôle tout seul chaque lundi à 9 h, coller une fois dans PowerShell :")
    dire("  schtasks /create /tn 'Plateforme %s' /sc weekly /d MON /st 09:00 /tr 'py -3 -X utf8 \\\"%s\\\" hebdo -p %s'" % (p.nom, Path(__file__).resolve(), p.nom))


def c_exporter(a):
    from lib import controle, regles, suivi
    from lib.pages import Generateur
    p = trouver(a.projet)
    err, ale, ch = regles.verifier(p)
    if err:
        lister("ERREURS", err)
        raise Erreur("Export refusé : %d règle(s) enfreinte(s)." % len(err))
    r = Generateur(p).tout()
    err, ale2, ch2 = controle.controler(p)
    if err:
        lister("ERREURS", err)
        raise Erreur("Export refusé : %d erreur(s) dans les pages." % len(err))
    f = suivi.exporter(p)
    lister("Alertes", ale + ale2, 15)
    chiffres(ch)
    chiffres(ch2)
    if ch["adresses vérifiées"] < ch["adresses distinctes"]:
        dire("  Liens à vérifier : %d sur %d (commande « liens »)" % (ch["adresses distinctes"] - ch["adresses vérifiées"], ch["adresses distinctes"]))
    reste = [str(n) for n, _ in ETAPES if p.etat().get("etapes", {}).get(str(n), {}).get("etat") != "fait"]
    if reste:
        dire("  Étapes non notées comme faites : %s" % ", ".join(reste))
    dire("Site prêt : %s\nArchive à envoyer chez l'hébergeur : %s (%.2f Mo)" % (p.sortie, f, f.stat().st_size / 1e6))


def main():
    ap = argparse.ArgumentParser(prog="plateforme", description="Constructeur de plateforme", formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = ap.add_subparsers(dest="cmd", metavar="commande")

    def cmd(nom, f, aide, projet=True):
        x = sp.add_parser(nom, help=aide)
        x.set_defaults(f=f)
        if projet:
            x.add_argument("-p", "--projet", help="nom du dossier dans projets/ (inutile s'il n'y en a qu'un)")
        return x
    x = cmd("formulaire", c_formulaire, "ouvrir le formulaire de départ", False)
    x.add_argument("--port", type=int, default=8790)
    x.add_argument("--sans-navigateur", action="store_true")
    x = cmd("servir", c_servir, "voir le site engendré dans le navigateur")
    x.add_argument("--port", type=int, default=8790)
    x.add_argument("--sans-navigateur", action="store_true")
    x = cmd("nouveau", c_nouveau, "créer un projet", False)
    x.add_argument("--domaines", required=True)
    x.add_argument("--banques", default="")
    x.add_argument("--nom")
    cmd("etat", c_etat, "où en est le projet")
    x = cmd("etape", c_etape, "noter l'avancement d'une étape")
    x.add_argument("numero", type=int)
    x.add_argument("etat", choices=["en-cours", "fait", "a-refaire"])
    x.add_argument("note", nargs="?", default="")
    x = cmd("ajouter", c_ajouter, "ajouter des lignes à un tableau, sans doublon")
    x.add_argument("table")
    x.add_argument("fichier")
    cmd("verifier", c_verifier, "vérifier les données (règles)")
    cmd("generer", c_generer, "engendrer toutes les pages")
    cmd("controler", c_controler, "contrôler les pages engendrées")
    x = cmd("liens", c_liens, "contrôler les liens, un par un")
    x.add_argument("--tout", action="store_true", help="recontrôler aussi les liens vus depuis moins de 7 jours")
    x.add_argument("--url", nargs="+", help="essayer des adresses avant de les ajouter")
    x.add_argument("--fichier", help="essayer les adresses d'un fichier (une par ligne)")
    x = cmd("lire", c_lire, "lire un PDF ou une page du Web", False)
    x.add_argument("url", nargs="+")
    x.add_argument("--chercher", help="motif : donne la page (#page=N) où il apparaît")
    x.add_argument("--pages", help="ex. 2-5")
    x.add_argument("--liens", nargs="?", const=".", help="lister les liens de la page (motif facultatif)")
    x.add_argument("--longueur", type=int, default=6000)
    cmd("manques", c_manques, "chapitres et épreuves à compléter")
    cmd("courriels", c_courriels, "écrire les modèles de courriel (rien n'est envoyé)")
    cmd("hebdo", c_hebdo, "contrôle hebdomadaire : liens et nouveautés")
    cmd("exporter", c_exporter, "vérifier, engendrer, contrôler et mettre le site en archive")
    a = ap.parse_args()
    if not a.cmd:
        ap.print_help()
        return 0
    try:
        return a.f(a) or 0
    except Erreur as x:
        dire("ERREUR : %s" % x)
        return 1


if __name__ == "__main__":
    for s in (sys.stdout, sys.stderr):
        try:
            s.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass
    sys.exit(main())
