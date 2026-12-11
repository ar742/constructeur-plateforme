# Étape 6 — Analyses et statistiques

**But** : `analyses/…json` (bouton « Analyse » des annales) et `volets.json` (clic sur une épreuve).

- Source unique : les énoncés et les **rapports du jury lus**. Chaque conseil cite les épreuves qui l'illustrent. Chaque chiffre (copies, moyenne, écart-type) vient d'un rapport.
- Analyse d'une matière : un texte de trois lignes, trois à six conseils (titre + une ou deux phrases), trois à six erreurs relevées par les jurys, une phrase par banque. Le moteur calcule lui-même la part de chaque chapitre.
- Volets : les épreuves dont le rapport apporte quelque chose. Sujet (ce qu'il demande), difficultés, préparation, résolution : une ou deux phrases chacun, pas de corrigé intégral, pas de citation longue.
- Ton neutre : « le jury attend », « à éviter » ; ni reproche, ni slogan.
- Oraux : même forme (`--oraux.json`), d'après les rapports d'oral.
