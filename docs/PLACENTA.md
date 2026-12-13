<!-- SPDX-License-Identifier: CC-BY-NC-SA-4.0 -->
# Placenta 1.1.0 — présentation Monolithe et calculs intégrés

## Mutualisation dans Monolithe Bordeaux

Depuis le hub, les deux types d’examen ouvrent la même trame médicale pour chaque configuration. Le parcours fœtopathologique enchaîne Dossier, Macroscopie, Microscopie et Conclusion. Il lit le terme et les autres données disponibles dans le dossier. Le parcours placentaire seul présente en plus Identité, Circuit du prélèvement, Grossesse actuelle, Antécédents médicaux et Facteurs de risque de la grossesse en cours. Les sections médicales y sont numérotées de 7 à 9.

Après création d’un examen placentaire seul, le hub ouvre directement le choix du formulaire placentaire. Les boutons conservent le choix actif et grisent les autres configurations. Le choix est enregistré pour le dossier et restitué à la réouverture. Le bouton « Changer de configuration » réactive les choix sur le dossier ouvert. La confirmation enregistre la saisie en cours, reprend les données compatibles et conserve les autres dans leur configuration ou version d’origine. La création et la recherche d’un autre dossier passent par la liste des dossiers. Le hub demande confirmation avant de quitter une saisie modifiée. Le titre indique la configuration. Les sections 1 à 6 recueillent les données administratives et cliniques. Si le dossier comporte une ancienne saisie administrative, ses valeurs restent disponibles dans le formulaire et les corrections sont enregistrées avec le placenta.

Dans Grossesse actuelle, les antécédents FCS et IVG sont alignés sur une même ligne dans les deux parcours. Le formulaire placentaire seul conserve un bloc Poids de naissance et Sexe par enfant. Les anciennes valeurs FCF restent dans les dossiers. « Grossesses précédentes » est omise du formulaire et du compte rendu placentaire seul. Les données historiques de cette rubrique restent dans le dossier. Les deux modalités de diabète gestationnel sous régime sont exclusives dans les facteurs de risque de la grossesse en cours. La case « Autre » ouvre un champ de précision, restitué dans le compte rendu lorsque la case est cochée.

### Audit et corrections par rubrique

| Rubrique | Divergence relevée avant mutualisation | Correction et différence conservée |
|---|---|---|
| Organisation et navigation | Le singleton associait des champs cliniques à la macroscopie et utilisait ses propres contrôles. Les gémellaires présentaient les renseignements dans l’éditeur quel que soit le parcours. | La navigation et la numérotation dépendent du parcours. Les champs médicaux et les composants interactifs sont identiques entre les deux parcours à configuration égale. |
| Antécédents médicaux et obstétricaux | « Autre » nécessitait une sélection préalable dans les antécédents médicaux. Les deux modalités sous régime étaient absentes des facteurs de la grossesse en cours. | « Autre » est saisissable immédiatement dans les antécédents médicaux. Les deux modalités sous régime sont proposées pour la grossesse en cours du placenta seul. Le compte rendu de l’examen complet conserve la restitution des facteurs des grossesses précédentes. |
| Galette placentaire | Mesures d’ensemble et mesures par jumeau réparties différemment selon la configuration. | En BCBA fusionnés, MCBA et MCMA, la galette commune réunit les dimensions, le poids, la forme, la complétude, la réception et les conditions de pesée. Deux blocs distincts réutilisent les dimensions et le poids pour les territoires. |
| Terme et calculs | Table Redline pour le singleton et saisie manuelle pour les BCBA séparés. | Le terme et les conditions de pesée réutilisent le bloc existant. La masse totale fraîche parée est comparée aux seuils P10, P25, P75 et P90 de Pinar pour BCBA fusionnés et MCBA. |
| Membranes et plaques | Les variantes du formulaire divergeaient sur les libellés, les champs libres et les champs conditionnels. | Les trois configurations à masse commune partagent un bloc de membranes, un bloc de plaque choriale et un bloc de plaque basale. |
| Cordon | Les configurations avaient des regroupements distincts. | Les deux cordons reprennent les mêmes champs, dont les trois modalités de repérage, avec une saisie indépendante. |
| Tranches et prélèvements | Taille maximale, présentation des remarques, mesure de la NIDF et total des blocs divergeaient. | Deux blocs de tranches réutilisent les items existants avec une saisie indépendante. Un total de blocs documente l’ensemble du prélèvement. |
| Microscopie | En monochorial, elle était limitée à la masse commune et aux deux cordons. | Une membrane interamniotique est proposée selon la configuration. La proposition reste éditable et apparaît dans le compte rendu après saisie ou reprise explicite. Tous les sous-items microscopiques existants sont disponibles pour chaque jumeau. |
| Immunohistochimie | La masse commune recevait une seule étude en monochorial. | Une étude indépendante par jumeau dans chaque configuration gémellaire. Les études historiques de masse commune conservent leur attribution initiale. |
| Conclusion | Les quatre configurations gémellaires proposaient les conclusions individuelles et globale. | La caractérisation de la masse commune est proposée avant les deux conclusions individuelles. Les anciennes conclusions communes restent dans les données historiques. |
| Compte rendu et copie Word | Les gabarits autonomes et le compte rendu complet présentaient le placenta et l’immunohistochimie différemment. | Les constatations communes passent par le même rédacteur. L’immunohistochimie suit la microscopie correspondante. Les rubriques vides sont omises. Le compte rendu autonome inclut les renseignements cliniques utiles. Le compte rendu complet intègre les constatations placentaires au dossier. |

### Répartition des composants

- `Macro/placenta_gemellaire.html` construit les sections selon le parcours et la configuration en réutilisant les mêmes contrôles de saisie, calendriers, rubriques anatomiques et gestionnaires de champs conditionnels. Les variantes des formulaires par configuration et par jumeau sont remplacées par une construction paramétrée à partir de `hub/app/placenta_formulaire.json`.
- `hub/app/web/placenta-immunohistochimie/` porte le référentiel et l’éditeur commun. `hub/app/placenta_immunohistochimie.py` produit le texte commun. Les références techniques des nouveaux anticorps restent à renseigner.
- `hub/app/placenta_redaction.py` porte la rédaction macroscopique, microscopique et les conclusions structurées. Les assemblages du compte rendu déterminent le nombre et l’intitulé des entités. Les gabarits partagent les rubriques du compte rendu et leurs conditions d’affichage.
- Les données singleton continuent d’utiliser les sections et clés du module historique. Les données gémellaires continuent d’utiliser leurs configurations. Les champs de cordon monochoriaux restent attribués à chaque jumeau. Une constatation ancienne par jumeau n’est pas attribuée automatiquement à la masse commune.
- Le formulaire singleton historique reste accessible à son adresse directe pour les anciens raccourcis. Les dix parcours du hub utilisent la trame commune.

### Fichiers du changement de configuration et de la trame à masse commune

- Sélection et reprise du dossier dans `hub/app/dossiers.html`, `hub/app/serveur.py`, `hub/app/ingest.py`, `hub/app/placenta_configuration.py` et `hub/app/web/liaison.js`.
- Formulaire partagé dans `Macro/placenta_gemellaire.html` et position du poids total dans `hub/app/percentiles_placenta.py`.
- Rédaction et rendu dans `hub/app/placenta_gemellaire.py`, `hub/app/placenta_redaction.py`, `hub/app/cr.py`, `hub/app/cr_complet.py` et les gabarits `complet.jinja2`, `placenta_gemellaire.jinja2`, `placenta_gemellaire_section.inc` et `synthese.jinja2`.
- Recette dans `tests/test_parcours_placentaires.py`, `tests/test_placenta_gemellaire.py` et `tests/test_percentiles_placenta.py`.

### Points médicaux à reprendre

| Configuration | Points à préciser lors de la validation médicale |
|---|---|
| BCBA à placentas fusionnés | Description de la fusion et répartition des constatations entre l’ensemble et les territoires. Préciser les conclusions qui dépendent de cette répartition et l’interprétation du poids. |
| MCBA | Description spécifique de la cloison et de son insertion, limites des territoires, cartographie vasculaire et critères de conclusion correspondants. |
| MCMA | Description propre à la poche commune, rapports entre cordons et partage de la masse. Préciser les critères de conclusion correspondants. |

La comparaison de la masse totale est limitée à 19–41 SA entières sur pièce fraîche parée. La colonne centrale de Pinar est une moyenne et les quatre centiles publiés servent à encadrer le poids, avec restitution des seuils exacts. L’étude ne fournit pas de courbe MCMA distincte et ne décrit pas les poids des territoires individuels. Valider localement le protocole de pesée et l’usage clinique du référentiel. [Pinar et al., 1996](https://pubmed.ncbi.nlm.nih.gov/9025888/)

### Recette Chrome

| Configuration | Examen fœtopathologique complet | Examen placentaire seul |
|---|---|---|
| Singleton | Réussi | Réussi |
| BCBA à placentas séparés | Réussi | Réussi |
| BCBA à placentas fusionnés | Réussi | Réussi |
| MCBA | Réussi | Réussi |
| MCMA | Réussi | Réussi |

Chaque essai utilise un dossier fictif et vérifie l’accès depuis le hub, le plan du formulaire, la récupération du terme, la saisie macroscopique et microscopique, le CD15 avec précision seule, la sauvegarde, la réouverture et le compte rendu. La comparaison des identifiants et types de champs médicaux contrôle l’identité des deux parcours pour chaque configuration. Les essais vérifient aussi l’indépendance des conclusions J1 et J2 dans le formulaire, le JSON portable, le compte rendu et le HTML transmis au presse-papiers pour Word.

La recette vérifie l’alignement de FCS et IVG ainsi que l’absence du champ FCF dans les deux parcours. Pour les cinq configurations de placenta seul, elle vérifie aussi le titre à l’ouverture et à la réouverture, l’alignement des autres paires de champs, la symétrie des blocs jumeaux et les facteurs de risque. Un dossier fictif ancien vérifie la conservation des données historiques et l’omission de FCF dans le compte rendu.

## Historique du module singleton

Les corrections sont réalisées sur `module_placenta`, puis fusionnées dans
`test-integration`. Point de départ de cette correction :
`ecac7375bc6823ed5d9ce8b393bda28b6790bd5c` pour la branche source,
`e6af2d1baf0f6a2f45063f28d7aa1036d75d23eb` pour l'intégration.
Aucune pull request vers Rémi n'est créée à ce stade.

## Présentation et contenu

Les styles des formulaires existants sont repris de `Macro/macro_placenta.html` :
jetons de couleur et de thème, largeur 920 px, en-tête, cartes, typographie,
champs, choix en boutons et boutons d'action. Les trois sections du formulaire
restent **Macroscopie**, **Microscopie**, **Conclusion**, dans cet ordre.
Les 32 champs, les 155 choix, leur ordre et les types de réponse sont inchangés.
Les champs du relevé restent facultatifs. Les métadonnées nécessaires au calcul
(terme et conditions de pesée) ne remplacent aucune question du relevé.

Les réponses à choix unique restent de vrais groupes radio accessibles, présentés
avec l'apparence des boutons de choix existants ; une réponse peut être effacée.
Le thème suit celui du hub. Le dossier et l'opérateur utilisent la liaison existante.

[Capture Placenta](captures/placenta-v110.png) ·
[Capture Macro placenta de référence](captures/placenta-reference.png).
Les captures montrent le dossier fictif fourni, aucune donnée clinique réelle.

## Calculs et mesures communes

Les moteurs Python et JavaScript utilisent les seuils Redline P10, P50 et P90 de
la table locale. Entre deux seuils, le rang est interpolé linéairement, arrondi
à une décimale et marqué « estimé ». Hors de ces seuils, seule la borne est
affichée. Le Z-score est calculé séparément à partir de la moyenne et de
l’écart-type. Aucune loi normale n’est utilisée pour en déduire un percentile.

Le terme administratif fait autorité et est affiché en lecture seule lorsqu'il
existe ; sans terme administratif, il peut être renseigné pour le calcul.
Un poids frais paré et des conditions connues sont nécessaires. À **19 SA**, les
quantiles publiés Redline ne sont pas exploités : le motif est affiché.
À **28 SA**, **214 g frais paré → P50**, Z brut −0,13636… . Un poids fixé ou un
protocole inconnu ne reçoit pas de position percentile.

Le résultat est affiché près des mesures et sauvegardé dans le document. Le
serveur le recalcule : il ne fait pas confiance à un résultat transmis par le
navigateur. Le hub et les comptes rendus reprennent les trois sections et le
résultat. Les anciens CR restent des versions historiques.

Le champ **Percentile placenta** reçoit la position calculée si aucune
transcription manuelle n'existe. Une saisie manuelle ou une ancienne valeur
reste préservée, distincte du résultat de référence affiché. Un bouton permet
de reprendre explicitement le résultat calculé. Le calcul ne transforme pas
un texte historique en chiffre ni ne l'efface silencieusement.

Quatre mesures sont partagées avec Macro placenta :

| Placenta | Macro placenta |
|---|---|
| Poids du placenta en g | Masse parée |
| Longueur placenta en cm | Grand axe |
| largeur placenta en cm | Petit axe |
| Epaisseur placenta en cm | Épaisseur |

À l'ouverture, les valeurs de Macro placenta remplissent les champs vides du
nouveau module. Une divergence déjà présente est affichée avec les deux valeurs ;
il faut confirmer les mesures retenues ou reprendre celles de Macro placenta.
À l'enregistrement au hub, les mesures numériques communes sont mises à jour
**dans les deux documents, dans une seule transaction SQLite**. Cela fonctionne
également lorsqu'on modifie puis enregistre Macro placenta. Les constatations
propres aux autres champs et les clichés sont conservés, et les versions
antérieures restent dans l'historique. Aucun Macro placenta vide n'est créé.

Une réponse courte vide ou non numérique reste conservée dans Placenta mais
ne supprime pas une mesure numérique de Macro placenta. L'absence de mesure
utilisable est signalée dans le calcul. Le terme SLO n'est jamais modifié pour
obtenir un percentile. Les formulaires ouverts sur une version périmée sont
bloqués à l'enregistrement (HTTP 409) et demandent de relire les données.

Aucune migration SQL nouvelle. Le document du formulaire reste en schéma
`0.1.0`, avec des métadonnées supplémentaires compatibles avec l'adaptateur
à plat. La définition des libellés est livrée dans `hub/app/` pour que la copie
du dossier applicatif reste lançable. La réindexation du dossier SLO a révélé une omission ancienne de la
table `examen_clinique_retention` dans les tables à vider : cette omission est
corrigée pour permettre de réindexer sans doublon.

## Essayer la branche autonome

Dans un clone de `module_placenta`, avec Python 3.10+ :

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install flask pillow
python hub/outils/importer_placenta_demo.py --base "/chemin/vers/base-test-placenta"
python hub/app/serveur.py --port 5005 --base "/chemin/vers/base-test-placenta"
```

L'importeur utilise le fichier exact `hub/exemples/DEMO_SLO_001.json` inclus
sur la branche. Il refuse de remplacer un dossier SLO déjà présent. Les bases
et nouvelles saisies ne sont pas versionnées. Ouvrir http://127.0.0.1:5005,
le dossier **DEMO_SLO_001**, puis **Placenta → Le saisir maintenant**.
Les mesures de Macro placenta sont reprises sans les ressaisir.

Sous Windows : `py -3 -m venv .venv`, puis remplacer `python` dans les commandes
par `.\.venv\Scripts\python.exe`. Le lanceur Windows existant peut aussi être
utilisé avec Flask installé. Le module ne nécessite aucun fichier d'une autre branche.

## Tests sur la branche autonome — 15 novembre 2026

Linux, Python 3.12, Chromium 156 via Playwright. Pas d'essai natif Mac/Windows.

- **5 tests d'intégration/protection réussis**, dont un parcours du vrai serveur
  sur **5005**, avec le fichier SLO exact, une base temporaire, fermeture du
  navigateur et arrêt/redémarrage du serveur ; les trois sections et les
  résultats sont retrouvés. Les huit saisies source et les deux CR historiques
  sont conservés lorsque leurs mesures ne sont pas modifiées.
- Comparaison des styles calculés avec Macro placenta : corps, largeur,
  en-tête, titre, cartes, champs, choix non sélectionnés et sélectionnés,
  dans les **quatre thèmes**. Captures inspectées ; affichage mobile sans
  débordement horizontal. Le contenu des cartes reste propre au module.
- Les **32 champs / 155 choix** sont comparés au relevé ; les libellés ne sont
  pas corrigés. **918 cas Python/JavaScript** du moteur existant concordent.
- Test positif **28 SA / 214 g → P50** et synchronisation inverse **321 g → P90** ;
  protocole fixé/inconnu exclus, résultats falsifiés recalculés par le serveur.
- Conservation des clichés (archive base64 comprise), clés supplémentaires,
  textes historiques, autres constatations et historique ; conflit de version
  bloqué avant toute écriture. Réponses non numériques conservées sans supprimer
  une mesure existante. Réindexation et intégrité SQLite vérifiées.
- Les CR complet, synthèse et placentaire contiennent les nouvelles sections.
  **75 contrôles existants des CR réussis**, ainsi que le banc historique
  `verifier_placenta.py` adapté à la synchronisation des mesures.
- Aucune erreur JavaScript dans le parcours final.

Les essais intermédiaires ont révélé et permis de corriger la fausse alerte de
perte de données quand un résultat calculé devient inapplicable, ainsi que le
doublon de réindexation de la rétention clinique mentionné plus haut.

Pour reproduire : installer `playwright` pour Python, puis
`python -m playwright install chromium`. Exécuter :

```sh
python -m unittest discover -s tests -p 'test_*.py' -v
python hub/outils/verifier_placenta.py
python hub/outils/verifier_cr.py
```

Le premier banc accepte `MONOLITHE_CHROMIUM` pour utiliser un navigateur déjà
installé ; le banc historique accepte `--chromium /chemin/chromium`.

## Libellés incomplets conservés — à vérifier avant correction


Les 13 occurrences suivantes semblent tronquées (la proposition de grade 2
est répétée dans deux questions) :

| Question | Libellé conservé |
|---|---|
| Membranes | de grade 2 - sévère (au moins 3 micro-abcès sous-choriaux, ou polynucléaires neutrophiles |
| Cordon micro | de grade 2 - sévère (polynucléaires neutrophiles confluents dans la parois des vaisseaux |
| Plaque choriale vaisseaux | hyperplasie histiocytaire chorionique (infiltrat lympho-histiocytaire lichénoïde de |
| Plaque choriale inflammation | de grade 2 - sévère (au moins 3 micro-abcès sous-choriaux, ou polynucléaires neutrophiles |
| Villosités | avance de maturation villositaire: villosités terminales hypotrophiques, avec un axe |
| Villosités | lésions de villite chronique (infiltrat inflammatoire à prédominance lymphocytaire, |
| Villosités | de haut grade (plusieurs foyers dont 1 foyer ‹ |
| Villosités | dystrophies villositaires avec villosités de grande taille, anfractueuses, présentant |
| Chambre intervilleuse | intervillite chronique d'étiologie indéterminée d'accompagnement (infiltrat inflammatoire |
| Chambre intervilleuse | intervillite chronique d'étiologie indéterminée de grade 1 (infiltrat inflammatoire à prédominance |
| Chambre intervilleuse | intervillite chronique d'étiologie indéterminée de grade 2 (infiltrat inflammatoire à prédominance |
| Chambre intervilleuse | intervillite chronique d'étiologie indéterminée de grade 3 (infiltrat inflammatoire à prédominance |
| Conclusion | des dystrophies villositaires fréquemment retrouvées dans les aneuploïdes ou |

Les graphies inhabituelles (`cubigue`, `foetalec(RIF)`, `avaculaires`,
`esamine`, `maternal foor infarct`, etc.) restent inchangées.
**Thrombose sous-choriale épaisseur max en cm** conserve son type choix unique
et sa seule réponse **Option 1** ; aucune mesure numérique n'est substituée.

Dans l'éditeur du Google Form, vérifier les contraintes de réponse courte
(nombre, plage, expression régulière), le caractère obligatoire des questions,
les éventuels sauts de section selon les réponses, les fins de libellés et la
configuration native Other du champ Cordon. Ces paramètres n'ont pas été
vérifiés dans l'éditeur et ne sont pas inventés ici. Seul **Autre + texte libre**
de **Cordon** révèle un texte libre ; **autre** dans **Cordon d'insertion** est
une réponse fixe. Le bouton d'effacement permet de laisser chaque choix vide.
