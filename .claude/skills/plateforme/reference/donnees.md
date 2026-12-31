# Les données d'un site

Tout est dans `projets/<nom>/donnees/`, y compris les sous-dossiers `programme/`, `analyses/`, `qcm/`, `labos/`, `infos/`. Texte en UTF-8, avec les accents. Les tableaux `.tsv` ont une ligne de titres, une ligne par élément, des **tabulations** entre les cases ; ils s'ouvrent dans un tableur. `ajouter <table> <fichier.tsv>` ajoute sans doublon et refuse les adresses interdites. Deux valeurs dans une case : séparées par une espace.

## `site.json`

```json
{
 "nom": "Prépa ECG", "adresse": "", "editeur": "", "annee": "2026-2027", "polices": "google",
 "textes": {"accueil_titre": "…", "accueil_texte": "…", "p1_titre": "…", "p2_titre": "…", "filiere": "Filière", "domaine": "Domaine", "banque": "Banque", "vue_ecrits": "Écrits", "sujets_de": "de concours"},
 "filiere_annales": "ECG2",
 "filieres": [{"id": "ECG1", "nom": "ECG, 1re année", "court": "ECG 1"}, {"id": "ECG2", "nom": "ECG, 2e année", "court": "ECG 2", "inclut": ["ECG1"]}],
 "domaines": [{"id": "ESH", "nom": "Économie, sociologie et histoire", "court": "ESH", "icone": "courbe"}],
 "banques": [{"id": "BCE", "nom": "BCE", "couleur": "bleu", "site": "https://…", "officiel": true}],
 "types_ressources": [{"id": "cours", "nom": "Cours", "couleur": "accent"}]
}
```

- `filieres` : les parcours ou années (« L1 », « CRFPA », « Agrégation externe »). `inclut` : la 2e année revoit la 1re. Une seule filière : le menu disparaît. `filiere_annales` : celle qu'affichent d'abord les annales.
- `domaines` : les matières. `filieres` (facultatif) : les seules filières où la matière est enseignée, `["ECT"]`. `icone` : balance, courbe, globe, livre, colonne, bulle, plume, cloche, atome, hexagone, arbre, croix, tete, etoile, et pour les métiers toque, outil, ciseaux, fleur, ancre, maison, voiture, panier, eclair, goutte, route, flocon (absente : livre). Au-delà de huit matières dans une filière, le menu passe en grille.
- `couleur` d'une banque : vert, bleu, rouge, violet, orange, rose, olive, petrole, brun, ardoise, encre, gris. Types de ressources : accent, green, bleu, petrole, violet, gold, rouge.
- Mots adaptés au domaine par `textes` : `filiere`, `domaine`, `banque` (« Parcours », « Métier », « Origine »…), `vue_ecrits` (« Épreuves » au lieu d'« Écrits »), `sujets_de` (« d'examen » au lieu de « de concours »), `concordances` (comment les épreuves ont été rattachées aux chapitres ; par défaut, le moteur l'écrit selon que le rattachement est automatique ou non).
- `polices` : `google` ou `systeme` (rien n'est chargé ailleurs ; sur iPad et Android, les PDF s'ouvrent alors dans un onglet, car leur affichage à côté de la page passe par le lecteur de Google).
- `affichage` : `cote` (par défaut : sur ordinateur et tablette, les documents s'affichent à droite de la page) ou `onglet` (toujours un nouvel onglet).

## `programme/<filiere>--<domaine>.json`

```json
{"officiel": {"url": "https://…pdf", "titre": "Programme officiel"},
 "chapitres": [{"id": "e11", "num": "1.1", "titre": "Les fondements de l'économie", "partie": "Module 1",
   "notions": [{"id": "e111", "titre": "Les acteurs et les grandes fonctions"}]}]}
```
Champ facultatif `"mots"` d'un chapitre : mots clés qui aident le tri sans Claude ; en histoire, une période s'y écrit `1789-1815`. Même programme qu'une autre filière : `{"comme": "ECG1--ESH"}`. Le nom du fichier reprend les `id` de `site.json`, majuscules comprises : `ECG1--ESH.json`. Les `id` de chapitres et de notions, courts, en lettres et chiffres, sont uniques dans tout le site : ce sont eux que visent `ressources.tsv` (`cible`), `concordances.tsv` et les QCM (`N:`).

## Tableaux

| Fichier | Colonnes | Remarques |
|---|---|---|
| `sources.tsv` | id, nom, url, type, hotes, contact, veille, remarque | type : officiel, universite, professeur, video, autre. `hotes` : noms de domaine. `veille` : `oui` (nouveaux PDF de la page `url`), ou des adresses ; `+https://…` surveille aussi les nouvelles pages |
| `ressources.tsv` | cible, type, libelle, url, source, note, etat | `cible` : chapitre(s) ou notion(s). `etat` : vide ou `retire` |
| `epreuves.tsv` | id, annee, banque, epreuve, filieres, domaines, vue, sujet | id : `bce-2026-esh-hec`. vue : `ecrits` ou `oraux`. `filieres` et `domaines` : `*` = toutes |
| `documents.tsv` | epreuve, nature, libelle, url, source, note, etat | nature : enonce, rapport, methode, corrige, video, info, autre. `#page=N` permis |
| `concordances.tsv` | chapitre, epreuve, theme | chapitre ou notion ; `theme` : trois à six mots |
| `calendrier.tsv` | banque, evenement, debut, fin, url, note | dates AAAA-MM-JJ, officielles seulement |
| `ecartes.tsv` | url, raison | adresses qui ne doivent jamais revenir |

## `affichage.json`

Quels sites acceptent que leurs documents s'affichent à côté de la page. Écrit par `liens` et `hebdo`, jamais à la main, sauf `onglet` : les noms de sites à toujours ouvrir dans un nouvel onglet, `["www.exemple.fr"]`. `sites` : `tout`, `pdf` (ses PDF seulement), `pages` ou `aucun` ; `oui`, `non` : adresses qui font exception à la règle de leur site. Un site absent de la liste s'ouvre dans un nouvel onglet.

## Un exemple ou un catalogue

`exemples/<id>/catalogue.json` (ou `catalogue/<id>/`) le rend reconnaissable par l'état des lieux : `nom`, `note`, `reconnaitre` (mots qui le désignent, séparés par une espace, tirets dans les expressions), et `communs` (facultatif : `id` des matières communes à toutes les spécialités). Avec `communs`, nommer une spécialité (« CAP boulanger ») ne garde qu'elle et les matières communes, avec leurs liens, épreuves, QCM et calendrier.

## Textes et outils

- `infos/<id>.md` : page d'informations. En-têtes `titre:`, `desc:`, `surtitre:`, `menu:`, `ordre:`, ligne vide, puis du texte (`##`, `-`, `**gras**`, `[lien](https://…)`, `{{calendrier}}`, `{{affichage}}` : comment s'ouvrent les documents). « Bien utiliser » et « Méthodologie » sont fournies ; un fichier `utilisation.md` ou `methodologie.md` les remplace.
- `analyses/<filiere>--<domaine>--ecrits.json` (ou `--oraux`) : `{"texte": "…", "conseils": [{"titre", "texte", "epreuves": ["id"]}], "erreurs": ["…"], "banques": {"BCE": "…"}}`. Les parts de chapitres et le tableau par banque sont calculés.
- `volets.json` : `{"id d'épreuve": {"sujet", "notions", "difficultes", "preparation", "resolution"}}`, une ou deux phrases chacun ; champ inutile : absent.
- `qcm/<domaine>--<groupe>--<n>.txt`, un fichier par lot ; `<domaine>` est l'`id` du domaine, le reste sert à ranger les lots dans l'ordre (`ESH--1-fondements--1.txt`). Le titre affiché vient des en-têtes `titre:` et `groupe:`.

```
titre: Marchés, croissance, société
groupe: Programme de 1re année
Q: Énoncé de la question ?
+ une bonne réponse (une ou plusieurs)
- une mauvaise réponse
C: Correction, une à trois lignes. Ne jamais citer « la réponse A » : l'ordre est mélangé.
T: La méthode à retenir (facultatif).
N: e121 e122
E: bce-2025-esh-escp
```

- `labos/<nom-court>.json` (le nom du fichier devient l'adresse de la page) : un outil, `{"titre", "groupe", "ordre", "description", "type", …}` ou plusieurs sections `{"titre", …, "sections": [{…}]}` :

| type | pour | champs |
|---|---|---|
| `frise` | chronologie | `evenements: [{date, titre, texte, theme}]` |
| `cartes` | définitions, auteurs, arrêts, dates | `cartes: [{recto, verso, theme}]` |
| `association` | apparier | `paires: [["OTAN", "1949"]]`, `taille` |
| `courbes` | modèles à curseurs | `parametres: [{id, nom, min, max, pas, valeur, unite}]`, `x` et `y`: `{nom, min, max}`, `courbes: [{nom, formule, couleur, pointille}]`, `points`, `lecture: [{nom, formule, unite}]`, `hypotheses` |
| `methode` | dissertation, commentaire, cas pratique | `sujets: [{texte, source, lien}]`, `etapes: [{titre, duree, consigne, aide}]` |
| `libre` | un outil propre au domaine | `fichier` : un fichier `.html` voisin (contenu de page et script, sans rien charger d'ailleurs) |
