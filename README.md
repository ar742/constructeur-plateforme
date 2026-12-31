# Constructeur de plateforme

**Deux réponses, un site complet.** Vous indiquez un domaine d'études (droit, économie, lettres, sciences, CAP, brevet…) et les examens ou concours préparés. Le travail se fait **sans intelligence artificielle, gratuitement** (l'outil dresse l'état des lieux du domaine, choisit matières, concours et sites, cherche, range, et ne vous interroge que sur les cas douteux) **ou avec Claude** (qui cherche, classe et rédige). L'outil construit un site qui recense, notion par notion, des cours, exercices et vidéos en accès libre, et, épreuve par épreuve, les annales officielles.

Il reprend la structure de **[MPCI Lab](https://enseignantpostbac.nexgate.ch)**, site de ressources et d'annales pour les classes préparatoires scientifiques (mathématiques, physique, chimie, informatique).

![Le formulaire de départ](captures/1-formulaire.png)

## Ce que l'on obtient

![Page d'accueil d'un site construit par l'outil](captures/2-accueil.png)

| Partie du site | Contenu |
|---|---|
| Programme par notion | le programme officiel, chapitre par chapitre ; cours, fiches, exercices, vidéos |
| Annales des examens et concours | une ligne par épreuve : énoncé, corrigé, rapport du jury ; écrits, oraux, classement par notion |
| Lecture à côté de la page | sur ordinateur et tablette, le document cliqué s'affiche à droite du site ; jusqu'à trois ensemble : énoncé, corrigé, vidéo |
| Analyse des épreuves | chapitres les plus présents, conseils et erreurs relevés par les jurys |
| Annales par chapitre, par filière et année | pages fabriquées d'elles-mêmes |
| Outils | chronologies, cartes de mémorisation, graphiques à curseurs, dissertation guidée |
| QCM | questions corrigées, renvoyant au programme et aux annales |
| Études et débouchés | effectifs, masters les plus demandés, universités par importance, concours et métiers (données publiques) |
| Informations, Sources | calendrier des concours, sites d'où viennent les documents |

| Programme par notion | Analyse des épreuves | QCM |
|---|---|---|
| ![Programme par notion](captures/3-notions.png) | ![Analyse des épreuves écrites](captures/4-annales-analyse.png) | ![QCM](captures/5-qcm.png) |

![Un sujet et son corrigé ouverts à côté du site](captures/9-documents.png)

Les documents restent sur les sites qui les publient. Le contrôle des liens relève ceux qui acceptent cet affichage : 71 % des documents de l'exemple CAP, 78 % de l'exemple ECG. Les autres s'ouvrent dans un nouvel onglet, signalé par « ↗ ».

Le site est fait de pages ordinaires : il s'ouvre d'un double-clic, se met en ligne chez n'importe quel hébergeur, s'affiche sur téléphone, en thème clair ou sombre.

## Deux façons de faire

| | Sans Claude | Avec Claude |
|---|---|---|
| Prix | gratuit | abonnement payant |
| Installation | Python seulement | Python et l'application Claude |
| Matières, examens, sites à explorer | proposés par l'outil, cochés d'avance : 42 disciplines et diplômes reconnus, 68 examens et concours, 205 sites vérifiés (cours, institutions, revues, musées, radio), jusqu'à 50 par domaine, classés par importance | trouvés par Claude |
| Recherche des documents | l’outil lit 50 sites page à page : une dizaine de minutes | Claude |
| Classement dans les chapitres | l'outil range seul, vous pose quelques questions (25 au plus par écran), tout peut se défaire | Claude classe, vous relisez |
| Analyses des épreuves, QCM | écrits par vous, dans des cadres prêts à remplir | rédigés par Claude |
| Contrôle des liens, pages du site, archive | automatiques | automatiques |
| Votre temps | un quart d'heure pour un premier site, puis la relecture | relecture |

On peut commencer sans Claude et continuer avec lui, ou l'inverse : les deux remplissent les mêmes tableaux.

![L'état des lieux du domaine, sans Claude](captures/7-etat-des-lieux.png)

![Les questions qui restent après le tri](captures/6-questionnaire.png)

### Domaines du catalogue

Programme détaillé, sites et concours sont déjà remplis.

| Domaine | Matières | Chapitres | Sites |
|---|---|---|---|
| CAP et BEP : matières générales et 44 métiers (cuisine, coiffure, petite enfance, électricité, vente…) | 50 | 142 | 71 |
| Prépas commerciales : ECG 1re et 2e années, ECT (BCE, Ecricome) | 7 | 90 | 27 |
| Droit : toutes les matières | 25 | 84 | 10, plus 40 proposés |
| Lettres : khâgne A/L, concours des ENS, session 2027 | 5 | 19 | 13 |

Pour les CAP, il suffit de nommer le métier : « CAP boulanger » ne garde que la boulangerie et les matières générales, avec leurs liens et leurs annales.

Brevet, baccalauréat, baccalauréat professionnel et BTS sont reconnus aussi : matières, sites et pages d'annales sont proposés. En quelques minutes et sans Claude, les essais ont rangé, en mathématiques, 169 sujets et corrigés du brevet, 206 du baccalauréat et 134 du BTS, et plus de 400 en physique-chimie de terminale. Dans les autres matières, l'outil en trouve peu seul : lui indiquer les sites.

Pour un autre domaine, l'outil propose les matières de la discipline (400 en tout). Le classement y gagne si on lui donne ensuite le programme officiel (PDF), dont il tire les chapitres.

## Commencer

1. Télécharger ce dossier (bouton vert **Code**, puis **Download ZIP**) et l'extraire.
2. Double-cliquer sur **`DEMARRER.bat`** (Mac, Linux : `sh demarrer.sh`), répondre, choisir avec ou sans Claude.
3. **Sans Claude** : le questionnaire s'ouvre dans le navigateur. **Avec Claude** : ouvrir le dossier dans l'application **Claude**, onglet **Code**, et taper **`/plateforme`**.

Tout est expliqué pas à pas dans le **[mode d'emploi](MODE-EMPLOI.md)**.

Il faut Windows, Mac ou Linux, et [Python](https://www.python.org/downloads/) 3.9 ou plus récent (gratuit).

## Ce qu'il faut savoir avant

- **Toutes les études conviennent** — université, classe préparatoire, école, lycée, collège, CAP, BTS, concours — à une condition : que des annales et des sites de cours ou d'exercices soient en accès libre. Si l'outil ne connaît pas le domaine, il demande les matières et les sites. Là où presque rien n'est publié, le site reste court, et l'outil le dit.
- **Des liens, pas de copies.** Le site renvoie vers les documents là où leurs auteurs les publient. L'outil n'en copie aucun.
- **Il faut relire.** Sans Claude, l'outil compare des mots et ne range que ce dont il est sûr ; les documents dont il doute restent hors du site, dans une liste à cocher. Parmi ceux qu'il range, quelques-uns sur cent sont mal placés. Avec Claude, les classements, analyses et QCM sont faits par une intelligence artificielle : le site le signale. Dans les deux cas, la relecture par un enseignant reste nécessaire.
- **Cela prend du temps** : avec Claude, de l'ordre d'une heure pour deux matières, une à plusieurs journées pour une prépa entière, en plusieurs séances.
- **Le site est léger** : 1 à 3,5 Mo pour les exemples fournis.
- **Rien ne part sans vous** : ni publication, ni courriel. Pour dresser l'état des lieux, l'outil interroge les données publiques du ministère (il envoie un numéro de discipline) et, pour une matière absente de ses listes, Wikipédia (il envoie le nom de la matière).
- **Les universités publient peu.** Sans Claude, l'outil les classe et les explore, mais la plupart réservent leurs cours à leurs étudiants : les documents viennent surtout des sites de cours, des institutions et des concours ; en philosophie, lettres et arts, aussi des revues, de la radio et des musées.

## Exemples fournis

`exemples/cap-bep` : les CAP et les anciens BEP (supprimés, dernière session en 2021). 6 matières générales et 44 métiers en 7 familles, 142 chapitres, 733 liens de cours et d'exercices, 626 épreuves de 2008 à 2026, 1 197 documents d'annales, 5 outils, 6 QCM ; toutes les adresses contrôlées en décembre 2026. Les cours en accès libre sont nombreux pour les matières générales, la cuisine, la vente, la petite enfance ou l'électricité ; rares pour la carrosserie, la maroquinerie ou la restauration collective. Pour neuf métiers (fleuriste, logistique, vente, maintenance des véhicules…), seuls des sujets blancs ont été trouvés.

![Le site des CAP : choix du métier, cours par notion](captures/8-cap.png)

`exemples/prepa-ecg` : les prépas commerciales (ECG 1re et 2e années, ECT), concours BCE et Ecricome. 7 matières, 90 chapitres, 384 liens de cours, 235 épreuves de 2021 à 2026, 802 documents d'annales, 4 outils, 4 QCM ; 1 195 adresses contrôlées. Les analyses, outils et QCM portent sur l'économie et la géopolitique ; les autres matières ont leurs programmes, leurs annales et de premiers liens, à compléter.

Les boutons « Sites d'exemple » du formulaire les ouvrent.

## Licence

[MIT](LICENSE) pour l'outil. Les documents vers lesquels pointent les sites restent la propriété de leurs auteurs.
