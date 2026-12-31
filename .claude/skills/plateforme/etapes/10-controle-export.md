# Étape 10 — Contrôle et export

## Première livraison

1. `liens`, `verifier`, `generer`, `controler` : zéro erreur ; alertes expliquées.
2. Ouvrir le site (`servir`) : accueil, notions, annales (trois vues), une page de chapitre, un outil, un QCM, les informations ; ordinateur et téléphone (375 px), thème clair et sombre. Sur ordinateur, ouvrir un corrigé et une vidéo : ils s'affichent à droite de la page, avec l'énoncé. Un document resté vide : son site refuse l'affichage ; ajouter son nom à la liste `onglet` de `affichage.json`.
3. `exporter` : le site est dans `site/`, l'archive dans `export/`.
4. Bilan en tableaux : pages, liens, épreuves, concordances, taille, durée ; ce qui reste à valider à la main ; décisions numérotées. **L'utilisateur met en ligne lui-même** (mode d'emploi, « Mettre en ligne »).

## `/plateforme hebdo`

1. `hebdo -p <nom>` : contrôle tous les liens et les pages surveillées ; le rapport est dans `controles/hebdo-AAAA-MM-JJ.md`.
2. Liens cassés confirmés : remplacer ou retirer (étape 4). « panne » : attendre la semaine suivante.
3. Nouveautés : lire, classer (étape 3) ; une nouvelle épreuve reçoit ses concordances (étape 5).
4. `exporter`, puis un compte rendu de dix lignes : corrigé, ajouté, à décider.

Une fois par an (rentrée) : nouvelle année scolaire dans `site.json`, calendrier, sujets de la session, versions de l'année des cours.
