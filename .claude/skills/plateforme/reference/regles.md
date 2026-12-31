# Règles du modèle

Elles viennent d'un site construit en près de 400 livraisons ; chacune répond à une erreur réelle. « moteur » : vérifié automatiquement, l'export est refusé. « toi » : à ta charge.

## Quels liens

| Règle | Qui vérifie |
|---|---|
| https seulement | moteur |
| PDF ou page qui s'ouvre directement : ni téléchargement forcé (`?download=true`, « attachment »), ni archive (.zip), ni page derrière une connexion | moteur |
| Contrôle d'un lien : HEAD, puis GET avant de le déclarer cassé ; « refuse » (403) = à ouvrir soi-même, ce n'est pas un lien mort | moteur |
| Un même document une seule fois par notion ; une adresse écartée (`ecartes.tsv`) ne revient jamais | moteur |
| L'officiel prime sur tout miroir : sujet et rapport sur le site de la banque, du ministère ou du jury, sinon rien d'autre qu'un corrigé | toi |
| Ordre de préférence : officiel (ministère, académies, jurys), université ou école, professeur, revue ou organisme professionnel, vidéo | toi |
| Sujet blanc, copie d'un sujet : le dire dans `banque` (« Sujet blanc », « copie du sujet »), jamais « officiel » | toi |
| Jamais un PDF (ni une adresse) portant le **nom complet d'un élève** : copies, travaux d'étudiants, listes d'admis | toi |
| Jamais le recueil ou le manuel numérisé d'un éditeur ; un site qui demande d'être retiré l'est le jour même | toi |
| Tri par **contenu** : ouvrir le document, lire le texte, puis le classer. Un titre de page ment souvent | toi |
| Un polycopié entier va sur la partie ou le premier chapitre, pas sur toutes les notions ; s'il est long, un lien par partie avec `#page=N` (page du PDF, trouvée par `lire --chercher`) | toi |
| L'année en cours remplace l'ancienne version d'un cours | toi |
| Un site qui interdit l'affichage à côté de la page est respecté : nouvel onglet, signe « ↗ » ; ni copie du document, ni détour | moteur |

## Où les ranger

- **Sujets et rapports officiels : annales (P2).** Cours, TD, exercices, devoirs d'un professeur : notions (P1). Jamais l'inverse.
- Une épreuve commune à plusieurs filières ou domaines garde **une seule ligne** (`filieres` et `domaines` acceptent plusieurs valeurs).
- Un chapitre porte le numéro et le titre du **programme officiel**, mot pour mot. `id` ne change jamais une fois le site en ligne ; `num` et `titre` ne sont que de l'affichage.
- **L'adresse d'une page ne change jamais** (`adresses.json`) : ne supprime pas ce fichier d'un site en ligne.
- Couleur d'un bouton = nature du document (énoncé, rapport, corrigé…) ; dans la vue par notion, couleur = banque.

## Comment écrire

- Libellés courts (au plus 60 caractères), sans nom de site ni de personne, sauf l'auteur d'un article : « TD », « Corrigé », « La crise de 1929 ».
- Français, vocabulaire officiel de la discipline ; pas de calque de l'anglais, pas de slogan, pas de superlatif.
- Analyses, volets, QCM : **uniquement d'après les énoncés et rapports lus**, signalés comme rédigés par une IA (le moteur l'écrit). Un chiffre vient d'un rapport, sinon il n'est pas écrit.
- Aucune comparaison désobligeante entre sites, professeurs ou établissements.

## Ménager les sites

- Une requête à la fois par site. Ne jamais essayer des adresses devinées en rafale : certains serveurs coupent la connexion une demi-heure.
- YouTube : le contrôle passe par l'adresse de la vidéo ; une chaîne entière n'est pas un lien utile sur une notion.
- Google Drive : seulement un fichier public s'ouvrant en `/view`, vérifié un par un.
- Un site muet trois fois de suite : attendre, y revenir plus tard.

## Pièges déjà rencontrés

- Sous Git Bash, un motif qui commence par « / » devient un chemin Windows : écrire `--liens 'cours/'`, pas `'/cours/'`.
- Un heredoc mange un niveau de « \ » : pour un fichier contenant des barres obliques inverses, utiliser l'outil d'écriture.
- Un antivirus peut bloquer Python ou Node vers l'extérieur : le moteur se rabat sur `curl`.
- Un PDF de sujet peut être une image : le texte est vide. Prendre l'intitulé dans le rapport du jury, ou lire l'image de la page.
- Certains serveurs répondent « text/plain » à HEAD, ou une page d'accueil à la place du PDF demandé (verdict « page ») : ouvrir et juger.
