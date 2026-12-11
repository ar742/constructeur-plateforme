# Étapes 0 et 1 — Domaine, cadres, filières, banques, programmes

**But** : `site.json` et `programme/*.json`, validés par l'utilisateur avant toute recherche de documents.

1. **Interpréter les deux réponses.** Domaine : quelles matières, quels parcours ou années ? Concours : lesquels existent vraiment, qui les organise, quelles épreuves écrites et orales ? Cherche et lis les **sites officiels** (ministère, légifrance, banque d'épreuves, jury). Réponse « à proposer » : propose les deux ou trois concours principaux du domaine.
2. **Lire les programmes officiels** (arrêtés, notices). Un chapitre = une entrée du programme ; une notion = un sous-titre. Repère : 5 à 12 chapitres par matière et par année, 2 à 5 notions par chapitre. Un concours sans programme publié (CRFPA, culture générale, note de synthèse) : des thèmes tirés des intitulés d'épreuves et des rapports du jury ; `officiel.url` renvoie à la page ou à l'arrêté qui décrit l'épreuve, et `officiel.titre` le dit (« Nature des épreuves »).
3. **Choisir les cadres** :
   - P1 : types de ressources propres au domaine (droit : `cours` Cours, `arrets` Fiches d'arrêt, `cas` Cas pratiques, `td` TD, `videos` Vidéos ; lettres : Cours, Textes, Explications ; économie : Cours, Fiches, Articles, Vidéos) ;
   - P2 : banques ; écrits, oraux ; années à couvrir (par défaut les cinq dernières sessions) ;
   - Informations : calendrier des concours, coefficients, règlements ;
   - Outils (étape 8) et QCM (étape 9), adaptés au domaine.
4. **Présenter le plan en un tableau court** : filières, matières, nombre de chapitres, banques, épreuves × années, cadres ; puis ce qu'il faut attendre (durée, nombre de liens, taille). Deux questions au plus : périmètre (complet, ou une matière d'abord ?) et nom du site. **Attendre l'accord.**
5. Écrire `donnees/site.json` (la commande `nouveau` ne le crée pas ; partir de l'exemple de [donnees.md](../reference/donnees.md) ou de `exemples/prepa-ecg/donnees/`) et les programmes, `verifier`, `generer` : le site vide s'ouvre déjà (`servir`). Montre-le.

## Ordres de grandeur à annoncer (mesurés sur un essai : 2 matières, 22 chapitres, 4 années, 2 banques)

| Pour une matière sur deux ans | Valeur |
|---|---|
| Liens de cours | 100 à 150 |
| Épreuves (4 années, 2 banques) | 15 à 20, soit 45 à 50 documents |
| Temps de Claude | 30 à 45 min |
| Taille du site | 0,2 à 0,3 Mo |

Le site ne contient que des liens : il reste léger. Ne promets pas 30 à 50 Mo ; n'ajoute rien pour y arriver.
