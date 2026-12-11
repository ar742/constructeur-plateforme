# Étape 4 — Corrections, courriels, validation

1. `liens -p <nom>` (en arrière-plan au-delà de 100 adresses). Traiter chaque verdict :

| Verdict | À faire |
|---|---|
| casse | chercher la nouvelle adresse sur le même site ; sinon `etat` = `retire` |
| telechargement, connexion, http | remplacer ou retirer |
| page | le PDF attendu est devenu une page : ouvrir, juger |
| refuse | le site refuse les robots : ouvrir dans le navigateur ; bon s'il s'affiche |
| panne | réessayer le lendemain avant de retirer |

2. Relire les **titres** rapportés par le contrôle (`controles/liens.json`) face aux libellés : un titre qui ne correspond pas trahit un mauvais lien.
3. Tirer au hasard dix liens par matière, les ouvrir, vérifier notion et niveau. Plus d'une erreur sur dix : reprendre le chapitre.
4. `courriels -p <nom>` écrit des modèles dans `courriels/` (information d'un auteur, lien mort, réponse à une demande de retrait). **Aucun n'est envoyé** : dis à l'utilisateur où ils sont.
5. Présenter : nombre de liens par matière, corrections faites, cas douteux numérotés. **Attendre la validation.** L'utilisateur signale des sites ou des documents : retour à l'étape 3 pour ceux-là.
