# Monolithe Bordeaux

Monolithe Bordeaux adapte **Monolithe Foeto**, créé par Rémi Mathevet, aux besoins de la fœtopathologie à Bordeaux. Ce dépôt public reste un fork du projet original. [Projet Monolithe Foeto](https://github.com/RemiMathevet/Monolithe_Foeto)

## Fonctionnalités

- Saisie administrative et clinique, biométrie, radiologie, autopsie, neuropathologie, macroscopie et microscopie.
- Examen placentaire seul ou intégré à un examen fœtopathologique complet. Le module couvre le placenta singleton, les BCBA à placentas séparés ou fusionnés, les MCBA et les MCMA.
- Étude immunohistochimique, reprise de dossiers JSON et génération de brouillons de comptes rendus. La copie enrichie permet de transférer un brouillon dans Word.
- Préparation d’un fichier pour BaMaRa selon le circuit décrit dans la documentation du hub. [Documentation du hub](hub/README.md)

## Installation et lancement

1. Télécharger une version publiée ou la branche **monolithe-bordeaux**. Décompresser le dossier de l’application.
2. Installer Python 3.10 ou plus récent. La première installation prépare un environnement Python local et ses dépendances. Le guide Windows décrit aussi la préparation d’un lot hors ligne pour la DSI. [Guide Windows](docs/INSTALLATION_WINDOWS_DSI_CHU_BORDEAUX.md)
3. Ouvrir **serveur.command** sur macOS ou **serveur.bat** sous Windows. Le hub ouvre son interface dans le navigateur habituel. [Hub local sur le port 5005](http://127.0.0.1:5005/)
4. Pour une première prise en main, créer un dossier fictif dans une base de recette locale.

Pour arrêter le serveur, faire **Ctrl+C** dans sa fenêtre de lancement. Sur macOS, fermer cette fenêtre du Terminal arrête aussi le serveur. Fermer la page du navigateur laisse le serveur en service.

## Données locales

La saisie, la base SQLite, les archives et les comptes rendus restent sur le poste. Sauvegarder la base locale avant une mise à jour et conserver son chemin. Après installation des dépendances, le hub peut fonctionner hors ligne.

Pour transférer un dossier choisi, exporter son JSON depuis la fiche, puis importer ce fichier manuellement sur le poste destinataire, dans l’environnement prévu pour ces données. La publication du logiciel ne transfère aucun dossier.

## Crédits et licences

**Monolithe Foeto** a été créé par **Rémi Mathevet**. Monolithe Bordeaux conserve les crédits, les références bibliographiques et les mentions de licence des fichiers d’origine. La licence principale figure dans le dépôt. Les composants qui portent une mention SPDX propre conservent cette mention. [Licence](LICENSE)
