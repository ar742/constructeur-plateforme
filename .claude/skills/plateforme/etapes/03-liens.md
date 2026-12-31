# Étape 3 — Remplissage des liens

**But** : `ressources.tsv` (P1), `epreuves.tsv` et `documents.tsv` (P2). C'est l'étape la plus longue. **Un chapitre à la fois ; enregistrer après chacun.**

## P2 d'abord : les annales (le squelette du site)

Par banque, puis par année, de la plus récente à la plus ancienne :
1. Sur le site officiel, relever énoncé, corrigé, rapport, statistiques (`lire <page> --liens pdf`).
2. Une ligne dans `epreuves.tsv` (avec l'intitulé du `sujet`, lu dans le document), puis une ligne par document.
3. Rapport unique pour plusieurs épreuves : `lire <rapport> --chercher "titre de l'épreuve"` donne la page ; `#page=N`.
4. Rapport général, commun à toutes les épreuves d'une session : un lien sur chaque épreuve concernée, libellé « Rapport général ».
5. Un document absent ne se remplace pas par un miroir : la case reste vide.

## P1 ensuite : les ressources par notion

Par chapitre, dans l'ordre du programme :
1. Parcourir les sources retenues ; relever les documents candidats.
2. **Ouvrir chacun** : `lire URL --longueur 1500` suffit en général. Il entre s'il traite la notion, au bon niveau, en accès libre. Un titre ne suffit jamais. Un plan de cours, un syllabus, une présentation, un sommaire ne sont pas des cours : les écarter.
3. Cible : la notion si le document ne traite qu'elle ; le chapitre s'il les couvre toutes. Deux notions au plus par lien.
4. Repère : 5 à 15 liens par chapitre, de natures variées. Au-delà, garder les meilleurs.
5. `liens --url …` sur les nouvelles adresses, puis `ajouter ressources <fichier.tsv>` (sans doublon, adresses interdites refusées). Écrire directement dans le tableau marche aussi : `verifier` contrôle les mêmes règles.

Nommer un corrigé comme son énoncé quand l'épreuve en a plusieurs (« Énoncé 2 », « Corrigé 2 » ; « TD 3 », « TD 3 — corrigé ») : le site les ouvre alors ensemble, à côté de la page.

À la fin de chaque matière : `liens` (il relève aussi quels sites acceptent cet affichage), `verifier`, `generer`, une phrase de bilan. Puis `manques` pour les trous : une seconde recherche ciblée par notion vide ; toujours rien : la laisser vide.
