# Mode d'emploi

Pour quelqu'un qui n'est pas informaticien. Windows d'abord ; les différences pour Mac sont signalées.

1. [Ce qu'il faut](#1-ce-quil-faut) · 2. [Installer](#2-installer) · 3. [Commencer un site](#3-commencer-un-site) · 4. [Les étapes](#4-les-étapes) · 5. [S'arrêter, reprendre](#5-sarrêter-reprendre) · 6. [Voir et corriger](#6-voir-et-corriger) · 7. [Mettre en ligne](#7-mettre-en-ligne) · 8. [Chaque semaine](#8-chaque-semaine) · 9. [Ce que l'outil ne fait pas](#9-ce-que-loutil-ne-fait-pas) · 10. [En cas de problème](#10-en-cas-de-problème)

## 1. Ce qu'il faut

| | Où | Prix |
|---|---|---|
| **Python** 3.9 ou plus récent | [python.org/downloads](https://www.python.org/downloads/) | gratuit |
| Pour le travail **avec Claude** seulement : l'application **Claude** pour ordinateur, avec un abonnement donnant accès à Claude Code | [claude.ai/download](https://claude.ai/download) | payant |
| Un hébergeur, seulement pour mettre le site en ligne | au choix | gratuit ou quelques euros par mois |

## 2. Installer

1. **Python** : le télécharger, lancer l'installation, **cocher « Add python.exe to PATH »**, puis « Install Now ».
2. **L'outil** : sur la page GitHub, bouton vert **Code** → **Download ZIP**. Clic droit sur le fichier reçu → **Extraire tout**. Choisir un endroit simple, par exemple `Documents`.
3. **Claude**, si l'on veut s'en servir : installer l'application et s'y connecter.

> Windows peut afficher « Windows a protégé votre ordinateur » au premier lancement : *Informations complémentaires*, puis *Exécuter quand même*. Le fichier `DEMARRER.bat` se lit avec le Bloc-notes : il ne fait qu'ouvrir le formulaire.

## 3. Commencer un site

1. Double-cliquer sur **`DEMARRER.bat`**. Une page s'ouvre dans le navigateur.
2. Répondre (deux réponses et un choix) :

| Question | Exemples |
|---|---|
| Domaine(s) d'études | « Droit civil et droit pénal, licence 2 et 3 » ; « Lettres et philosophie, khâgne » ; « Prépas commerciales ECG » ; « CAP boulanger » ; « Brevet des collèges » |
| Examen(s), banque(s) ou type(s) de concours | « CRFPA » ; « ENS, Banque d'épreuves littéraires » ; « BCE, Ecricome » ; vide : à compléter ensuite |
| Qui cherche et classe ? | **Moi-même, sans Claude** (gratuit) ou **Claude** (abonnement) ; on peut changer en cours de route |

3. Cliquer sur **Commencer**.
   - **Sans Claude** : l'état des lieux s'ouvre ; suivre le [tableau 4.1](#41-sans-claude).
   - **Avec Claude** : la page donne le nom du dossier et la phrase à taper. Dans l'application **Claude** : onglet **Code** → choisir le dossier de l'outil → taper **`/plateforme`** suivi du nom du site.

> Sans Claude, un nom de discipline ou de diplôme suffit (« Droit », « Psychologie », « CAP coiffure »). Avec Claude, **plus la demande est précise, meilleur est le site** : « Droit des obligations, préparation au CRFPA » donne un bon premier site, à élargir ensuite.

Avec Claude, celui-ci demande l'autorisation avant chaque nouveau type de commande. Celles qui commencent par `py -3 -X utf8 moteur/plateforme.py` sont celles de l'outil : on peut choisir « toujours autoriser ».

## 4. Les étapes

### 4.1 Sans Claude

**Un seul écran à valider**, l'état des lieux ; l'outil fait le reste, puis pose ses questions.

| Étape | Ce que fait l'outil | Ce que l'on fait |
|---|---|---|
| **1. État des lieux** (20 secondes) | reconnaît la discipline ou le diplôme ; affiche, pour l'université, étudiants, masters, établissements (données publiques du ministère) ; propose matières, examens, concours, et jusqu'à 50 sites du plus important au moins important | **décocher** ce qui ne convient pas, ajouter si l'on veut, puis **« Valider, chercher et trier »** |
| **2. Recherche et tri** (une dizaine de minutes) | lit les sites, insiste où il trouve, quitte ce qui ne donne rien ; range cours et annales dans le bon chapitre, établit leur type (cours, fiche, exercice, article, sujet, corrigé…), contrôle les liens, rattache les sujets aux chapitres | rien ; on peut fermer la page, pas la fenêtre noire. Les premiers documents rangés apprennent à l'outil à mieux ranger les suivants |
| **3. Questions** | montre les seuls documents qu'il hésite à ranger, la case probable cochée ; laisse les **« Peu sûrs »** hors du site, dans une liste | corriger s'il le faut, **Enregistrer** ; cocher les « Peu sûrs » que l'on veut garder (facultatif) |
| **4. Export** | contrôle tout et prépare l'archive | corriger ce qui est signalé |

Sous les questions, trois listes : **« Peu sûrs, laissés hors du site »** (l'outil a une idée du chapitre, sans preuve : cocher ceux qui conviennent, changer le chapitre au besoin), **« Rangés d'office »** (cocher « à revoir » ou « retirer ») et **« Écartés »** (cocher « reprendre »). Un bouton **annule tout le tri**. Un cours complet, qui couvre toute une matière, va dans un chapitre **« Toute la matière »**, en tête du programme.

**Comment les sites sont classés.** Les universités : nombre d'étudiants de la discipline (45 %), candidatures en master (45 %), emploi salarié après le master (10 %) ; trois liens classent selon un seul critère. Les institutions, concours, éditeurs et sites de cours : liste établie à la main, avec une importance de 0 à 100. La colonne « Ce qui le place là » dit pourquoi.

Les autres écrans, en haut de la page, sont facultatifs :

| Écran | Ce que fait l'outil | Ce que l'on fait |
|---|---|---|
| **Plan** | montre matières, concours, types de documents | corriger un nom, un cadre |
| **Programmes** | lit le programme officiel (PDF) et en propose le plan | relire ; corriger les titres |
| **Sites** | vérifie chaque adresse | garder, ôter, ajouter des sites |
| **Recherche** | recommence la recherche, en ne montrant que le neuf | cocher les sites, lancer |
| **Liens** | ouvre tous les liens et signale les morts | remplacer ou retirer |
| **Vue par notion** | propose les chapitres de chaque épreuve | cocher un à trois chapitres |
| **Analyses** | montre les rapports de jury et les chapitres les plus fréquents | écrire conseils et erreurs (facultatif) |
| **Informations** | met en page calendrier, mentions légales | remplir |
| **Outils** | fabrique frises, cartes, associations, méthodes à partir d'une liste | écrire une ligne par élément (facultatif) |
| **QCM** | fabrique des questions à partir des outils, ou reçoit les vôtres | relire, compléter (facultatif) |
| **Export** | contrôle tout et prépare l'archive | corriger ce qui est signalé |

Quelques repères :

- **Les grandes universités publient peu de cours en accès libre** : elles restent en tête de liste et sur la page « Études et débouchés », mais les documents viennent surtout des sites de cours et des concours. Donner à l'écran **Sites** l'adresse précise d'une page de cours rapporte plus que l'accueil d'une université.
- **Donner le programme officiel** (écran **Programmes**) améliore nettement le rangement, surtout hors du catalogue, où chaque matière n'a qu'un chapitre.
- **La recherche ne propose que ce qu'elle n'a jamais montré** : la relancer plus tard, ou avec plus de pages par site, donne du neuf.
- **Toutes les études conviennent**, de l'université au CAP, si des annales et des sites de cours ou d'exercices sont en accès libre. Devant un domaine qu'il ne reconnaît pas, l'outil demande d'indiquer soi-même matières, examens et sites, ou de cocher le diplôme le plus proche. Si la recherche ne trouve presque rien, il le dit.
- **Un diplôme à spécialités** (CAP) : nommer le métier. « CAP boulanger » garde la boulangerie et les matières générales ; « CAP » garde les 44 métiers.
- **Certains sites refusent d'être lus par un programme** : l'écran **Recherche** en garde la liste. Les ouvrir soi-même, copier les adresses des documents utiles, les coller dans la case (un titre peut précéder l'adresse) : l'outil demande ensuite où ranger chacun.
- **Les annales viennent d'abord des sites officiels** : la copie trouvée ailleurs (prépa, magazine) ne sert que si l'original manque.

### 4.2 Avec Claude

| Étape | Ce que fait Claude | Ce que l'on vous demande |
|---|---|---|
| 0-1. Plan | lit les programmes officiels, propose matières, chapitres, banques, cadres | **valider le plan** |
| 2. Sites | cherche les sites, en ouvre des documents | **retirer ou ajouter des sites** |
| 3. Liens | lit et classe les documents, chapitre par chapitre | rien : c'est la plus longue |
| 4. Corrections | contrôle chaque lien, relit, prépare des modèles de courriel | **trancher les cas douteux** |
| 5. Vue par notion | rattache chaque épreuve aux chapitres | rien |
| 6. Analyses | statistiques, conseils, erreurs relevés dans les rapports | rien |
| 7. Pages | pages par chapitre, par année, informations, sources | rien |
| 8. Outils | propose des outils adaptés au domaine | **choisir les outils** |
| 9. QCM | écrit des lots de questions corrigées | les relire |
| 10. Export | contrôle tout, prépare l'archive | **valider avant de mettre en ligne** |

**Durée et dépense, mesurées avec Claude** sur l'exemple fourni (deux matières, quatre années, deux banques) :

| | Exemple fourni | Une prépa entière (estimation) |
|---|---|---|
| Matières | 2 | 8 à 10 |
| Liens de cours et d'annales | 318 | 1 500 à 2 500 |
| Pages | 45 | 200 à 400 |
| Travail de Claude | environ une heure | une dizaine d'heures, en plusieurs séances |
| Taille du site | 0,5 Mo | 2 à 4 Mo |

Les étapes 3, 6 et 9 consomment le plus. Un abonnement de base atteindra sa limite plusieurs fois : le travail est enregistré, on reprend quand elle se renouvelle.

## 5. S'arrêter, reprendre

On peut fermer l'application à tout moment : tout est enregistré dans `projets/`, chapitre après chapitre. Pour reprendre, `DEMARRER.bat`, bouton **Questionnaire** du site ; ou bien rouvrir le dossier dans Claude et taper `/plateforme` suivi du nom du site.

Pour sauvegarder un site : copier son dossier, `projets/nom-du-site`, sur une clé ou un disque.

## 6. Voir et corriger

**Voir** : `DEMARRER.bat`, puis « Voir le site ». Ou ouvrir `projets/nom-du-site/site/index.html` d'un double-clic.

**Les documents à côté de la page.** Sur un ordinateur, ou une tablette tenue en largeur, un clic sur un document l'affiche à droite du site, qui reste à la même ligne.

| Geste | Effet |
|---|---|
| Cliquer sur un autre document | il prend la place du premier ; sur un écran large, le premier reste et le second seul est remplacé |
| **Garder** | le prochain clic ajoute un document (trois au plus, dont une vidéo) |
| Corrigé, rapport, vidéo d'une épreuve | s'ouvre avec l'énoncé |
| **Replier le site** | les documents prennent toute la largeur ; la bande de gauche rend le site |
| Barres orange | règlent les largeurs ; double clic : largeurs d'origine |
| **Fermer**, **Tout fermer**, Échap, « Précédent » | retour à la page |

Le signe « ↗ » annonce un nouvel onglet : le site du document interdit cet affichage, et l'outil respecte ce choix. C'est le contrôle des liens qui le relève : **le lancer au moins une fois**, sinon la plupart des documents s'ouvrent dans un nouvel onglet. Sur téléphone, rien ne change : un document, un onglet. Pour s'en passer tout à fait : case « toujours ouvrir les documents dans un nouvel onglet », écran **Plan**.

**Corriger sans Claude** : écran **Liens** du questionnaire pour un lien, **Programmes** pour un chapitre, **Plan** pour les matières et les concours.

**Corriger avec Claude** : le lui dire, simplement.

> « Retire le site untel. » · « Le lien sur la responsabilité délictuelle est mauvais. » · « Ajoute ce cours au chapitre 2 : https://… » · « Ajoute la session 2022. » · « Remplace le mot Concours par Examen. »

**Corriger soi-même** (facultatif) : les données sont des tableaux, dans `projets/nom-du-site/donnees`. Ils s'ouvrent dans LibreOffice ou Excel (séparateur : tabulation ; encodage : UTF-8) et se réenregistrent dans le même format. Puis demander à Claude de « refaire le site ». Les pages du dossier `site` ne se modifient pas à la main : elles sont refaites à chaque fois.

Les commandes, pour qui préfère s'en servir directement :

| Commande (dans PowerShell, depuis le dossier de l'outil) | Effet |
|---|---|
| `py -3 -X utf8 moteur/plateforme.py etat -p nom-du-site` | où en est le site |
| `py -3 -X utf8 moteur/plateforme.py generer -p nom-du-site` | refaire les pages |
| `py -3 -X utf8 moteur/plateforme.py liens -p nom-du-site` | contrôler les liens et relever ceux qui s'affichent à côté de la page (puis `generer`) |
| `py -3 -X utf8 moteur/plateforme.py exporter -p nom-du-site` | tout vérifier et préparer l'archive |

## 7. Mettre en ligne

L'archive est dans `projets/nom-du-site/export` (un fichier `.zip`).

| Hébergeur | Comment |
|---|---|
| Classique (avec un nom de domaine) | espace client → *gestionnaire de fichiers* → dossier du site (`www` ou `public_html`) → envoyer l'archive → *extraire* |
| GitHub Pages (gratuit) | nouveau dépôt public → *Add file* → *Upload files* → le **contenu** du dossier `site` → *Settings* → *Pages* → branche *main* |

**Ne donnez jamais à Claude le mot de passe de l'hébergeur.** Avant la première mise en ligne :

- indiquer l'adresse du site (écran **Plan**, ou à Claude : « l'adresse sera https://… ») : il ajoute le plan du site pour les moteurs de recherche ;
- ajouter des **mentions légales** (obligatoires en France : éditeur, hébergeur, contact) : écran **Informations**, ou demander la page à Claude, et la remplir ;
- les polices de caractères viennent de Google ; pour qu'aucune requête n'y parte : case « polices de l'ordinateur » de l'écran **Plan**, ou le dire à Claude.

Pour une mise à jour : refaire l'export et renvoyer l'archive. Les adresses des pages ne changent pas d'une fois à l'autre.

## 8. Chaque semaine

**Sans Claude** : écran **Liens**, « Contrôler tous les liens », puis **Recherche** pour les nouveautés, puis **Export**.

**Avec Claude** : taper `/plateforme nom-du-site hebdo` : contrôle de tous les liens, surveillance des pages d'annales, remplacement des liens disparus, compte rendu.

Le contrôle seul peut se lancer tous les lundis : la commande `hebdo` affiche la ligne à coller dans PowerShell. Le rapport arrive dans `projets/nom-du-site/controles`.

## 9. Ce que l'outil ne fait pas

| Limite | Conséquence |
|---|---|
| Sans Claude, l'outil ne trouve pas de sites inconnus | il explore ceux de ses listes (205 sites, 68 examens et concours), les universités de la discipline, et ceux qu'on lui donne |
| Sans Claude, il compare des mots, il ne comprend pas | parmi les documents rangés d'office, quelques-uns sur cent sont mal placés ; il ne juge pas la qualité d'un document |
| Sans Claude, il ne rédige rien | analyses et QCM sont à écrire soi-même ; un site sans eux reste complet pour les liens et les annales |
| Claude se trompe parfois | relire : un lien mal classé, une correction de QCM discutable, une date. Vérifier d'abord les QCM et les outils |
| Les documents appartiennent à leurs auteurs | le site n'en donne que le lien ; retirer sans discuter un lien dont l'auteur ne veut pas |
| Certains domaines ont peu de documents libres | droit et médecine : beaucoup de contenus payants ; métiers du bâtiment, carrosserie, maroquinerie : presque aucun cours en ligne, parfois aucun sujet officiel ; le site sera plus court |
| Certains sites refusent les robots (la Cour de cassation, ou la BCE après beaucoup de demandes) | l'outil n'insiste pas et en dresse la liste, écran **Recherche** : y choisir ses liens soi-même. Il ne contrôle pas plus de 200 liens d'un même site à la fois : relancer le contrôle pour les suivants |
| Un catalogue vieillit | le programme de khâgne et le thème de culture générale des prépas commerciales changent chaque année : ceux fournis valent pour la session 2027 |
| Certains sites interdisent d'afficher leurs documents à côté de la page (Ecricome, HEC, Éduscol STI pour ses pages…) | ils s'ouvrent dans un nouvel onglet, avec le signe « ↗ » |
| Les sujets anciens sont parfois des images | intitulé à recopier à la main |
| Les courriels ne sont pas envoyés | les modèles sont dans `courriels`, à relire et à envoyer soi-même |

## 10. En cas de problème

| Ce qui se passe | Que faire |
|---|---|
| `DEMARRER.bat` dit qu'il manque Python | réinstaller Python en cochant « Add python.exe to PATH » |
| La page du formulaire ne s'ouvre pas | recopier dans le navigateur l'adresse affichée dans la fenêtre noire |
| `/plateforme` est inconnu de Claude | le dossier ouvert n'est pas celui de l'outil : choisir celui qui contient `DEMARRER.bat` |
| « Limite atteinte » dans Claude | attendre l'heure indiquée, puis `/plateforme nom-du-site` |
| « Export refusé » | l'outil dit quelle règle n'est pas respectée : demander à Claude de corriger |
| Beaucoup de liens en « panne » | connexion coupée, ou antivirus : réessayer plus tard |
| Le site affiché n'a pas changé | recharger la page avec Ctrl + F5 |
| Aucun document ne s'affiche à côté de la page | écran **Liens**, « Contrôler tous les liens », puis « voir le site ». Il faut aussi une fenêtre assez large (plus de la moitié d'un écran d'ordinateur) |
| Un document reste vide à côté de la page | son site a changé de règle : lien « ↗ » en haut du document ; le prochain contrôle des liens le relèvera |
| Les vidéos s'ouvrent dans un onglet quand le site est ouvert d'un double-clic | YouTube l'exige ; elles s'affichent à côté de la page par « Voir le site », ou une fois en ligne |
| La recherche propose trop de documents sans rapport | retirer le site en cause à l'écran **Sites**, écarter le reste |
| L'état des lieux n'affiche pas de chiffres | le service public de données ne répond pas : bouton « Refaire l'état des lieux », ou continuer sans |
| « La page avait expiré » | l'outil a été relancé entre-temps : recommencer la dernière saisie |

Avec Claude, lui poser la question en recopiant le message affiché suffit presque toujours.
