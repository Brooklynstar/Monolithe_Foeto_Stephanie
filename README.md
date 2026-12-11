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
4. Pour une première prise en main, utiliser le dossier fictif fourni. [Dossier de démonstration](docs/DOSSIER_TEST_SLO.md)

La saisie, la base SQLite, les archives et les comptes rendus sont traités sur le poste. Après installation des dépendances, le hub peut fonctionner hors ligne. Les dossiers doivent être sauvegardés dans l’environnement local prévu à cet effet.

## État du développement

Les parcours placentaires ont été testés dans Chrome sur macOS avec des dossiers fictifs. La configuration du poste Windows du CHU reste à qualifier. Les conclusions placentaires spécifiques aux configurations monochoriales restent à valider. [État et validation du module placentaire](docs/PLACENTA.md)

## Crédits et licences

**Monolithe Foeto** a été créé par **Rémi Mathevet**. Monolithe Bordeaux conserve les crédits, les références bibliographiques et les mentions de licence des fichiers d’origine. La licence principale figure dans le dépôt. Les composants qui portent une mention SPDX propre conservent cette mention. [Licence](LICENSE)
