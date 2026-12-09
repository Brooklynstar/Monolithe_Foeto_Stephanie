# Installation de Monolithe Bordeaux sous Windows au CHU de Bordeaux

Ce guide s’adresse à la DSI et à l’équipe de fœtopathologie. Il décrit la préparation d’un poste pilote, l’installation hors ligne et la recette à réaliser avec un dossier fictif avant toute utilisation clinique.

**Statut de la recette** — Le poste Windows du CHU reste à qualifier. Les contrôles réalisés sur macOS couvrent du code commun et la logique d’amorçage. Ils ne valident pas l’exécution du fichier batch dans Windows, les politiques du poste, Edge ni le collage dans Word pour Windows.

## Poste cible et prérequis

- **Windows.** Privilégier un poste Windows 11 x64 maintenu par la DSI. Le lanceur utilise `cmd.exe` et CPython, disponibles sous Windows 10 et 11. Pour Windows 10, vérifier le cycle de support de l’édition installée et, le cas échéant, la couverture ESU. Le support standard de Windows 10 22H2 s’est terminé le 14 octobre 2025 pour les éditions courantes. [Cycle de support Microsoft](https://learn.microsoft.com/en-us/lifecycle/announcements/windows-10-end-of-support) · [FAQ Windows et ESU](https://learn.microsoft.com/en-us/lifecycle/faq/windows)
- **Python.** Fournir une installation complète de CPython Windows avec `venv`, `ensurepip` et `pip`. Le lanceur accepte Python 3.10 ou plus récent. La cible de recette proposée est Python 3.13 x64. La version mineure et l’architecture doivent correspondre à celles des roues. Une installation Python par utilisateur peut convenir si la politique du poste l’autorise. [Python 3.13 sous Windows](https://docs.python.org/3.13/using/windows.html)
- **Navigateur.** Prévoir Edge ou Chrome de bureau à jour, avec JavaScript et l’accès à `http://127.0.0.1:5005/`. Pour valider les deux navigateurs, exécuter la recette sur chacun. Google exige Windows 11 ou plus récent pour Chrome sur processeur ARM. [Systèmes pris en charge par Edge](https://learn.microsoft.com/deployedge/microsoft-edge-supported-operating-systems) · [Prérequis de Chrome](https://support.google.com/chrome/a/answer/7100626?hl=en-EN)
- **Word.** Prévoir Word de bureau autorisé pour le circuit documentaire du CHU. Monolithe produit un compte rendu HTML et le copie dans le presse-papiers avec sa mise en forme. L’utilisateur le colle dans Word puis enregistre le `.docx`. Le navigateur et la politique du presse-papiers doivent autoriser cette opération sur l’URL locale. [API presse-papiers](https://developer.mozilla.org/en-US/docs/Web/API/Clipboard_API) · [Contexte local de confiance](https://developer.mozilla.org/en-US/docs/Web/Security/Defenses/Secure_Contexts)

## Contenu à transférer

| À inclure dans le lot contrôlé | Rôle |
| --- | --- |
| `serveur.bat` à la racine | Point d’entrée quotidien |
| `hub/app/` et ses sous-dossiers de code, dont `web/`, `gabarits/` et `migrations/` | Application, lanceur Windows, référentiel immunohistochimique, modèles et schéma |
| `admin/`, `Macro/`, `Radio/` et `micro/` | Formulaires et grilles, avec leurs ressources associées |
| `hub/references/` | Tables de référence utilisées par les calculs avec la disposition par défaut |
| `hub/app/python/wheels/` | Roues Windows préparées et validées pour le poste |
| `LICENSE` et le présent guide | Licence et procédure |
| `hub/exemples/DEMO_SLO_001.json`, facultatif | Dossier de démonstration fictif pour les essais |

Conserver cette arborescence. Un lot constitué du seul dossier `hub/app/` ne contient pas les modules cliniques.

Exclure les environnements `.venv` macOS, les caches `__pycache__`, les fichiers `.DS_Store` et `._*`, les raccourcis `.command` et les binaires macOS. Exclure aussi `.venv-windows` lors d’un transfert d’un poste à l’autre. L’environnement est recréé sur le poste destinataire, car il dépend du chemin et du Python qui l’ont créé. [Environnements virtuels Python](https://docs.python.org/3.13/library/venv.html)

Le lot d’installation exclut les données de travail du Mac, notamment `hub.sqlite*`, `index.json`, `arrivee/`, `archive/`, `photos/`, `rejets/` et le `base_locale.txt` du poste d’origine. Une reprise de données, si elle est demandée, relève du circuit de transfert validé par la DSI. Les éléments facultatifs de BaMaRa et de la Biblio peuvent être distribués séparément selon le périmètre retenu.

## Préparation et installation initiale

1. Sur un poste de préparation autorisé avec le même Windows, la même architecture et la même version mineure de Python que la cible, utiliser une source de paquets approuvée par la DSI. Depuis la racine du lot, préparer toutes les roues, y compris les dépendances transitives de Flask et Pillow. Par exemple avec le Python 3.13 retenu et le lanceur `py` disponible. [Préparation d’un dépôt de roues avec pip](https://pip.pypa.io/en/stable/cli/pip_download/)

   ```bat
   py -3.13 -m pip download --only-binary=:all: --dest "hub\app\python\wheels" -r "hub\app\requirements.txt"
   ```

   Des roues compatibles avec la cible proposée sont publiées pour les deux dépendances directes. Le dépôt destiné au CHU doit aussi contenir toutes leurs dépendances transitives. [Roues Flask](https://pypi.org/project/Flask/#files) · [Roues Windows de Pillow](https://pypi.org/project/pillow/12.3.0/#files)
2. Conserver la liste et les empreintes des roues retenues avec le lot approuvé. Vérifier ce même lot lors de la recette hors ligne. Faire installer le Python approuvé pour la session prévue, via `py` ou un `python.exe` détectable dans le `PATH`. Si la DSI fournit une distribution applicative complète, la déposer dans `hub\app\python\` avec `python.exe`. Le lanceur accepte aussi un WinPython complet sous `hub\app\WPy*\`. Le ZIP Python embarquable sans `venv` ni `ensurepip` ne convient pas à cette procédure.
3. Copier le lot dans un dossier **local autorisé et accessible en écriture** pour la session prévue, par exemple `C:\Applications locales\Monolithe Bordeaux`. Éviter les dossiers réseau ou synchronisés pour la base SQLite.
4. Double-cliquer sur `serveur.bat` à la racine en session standard. Le lanceur crée `hub\app\.venv-windows\`, installe les roues sans index Internet et vérifie les dépendances. Il ouvre ensuite le navigateur par défaut sur `http://127.0.0.1:5005/`, après réservation et mise en écoute du port. Une roue manquante ou incompatible arrête l’installation avec un message.
5. Pour la recette, démarrer avec une base neuve. Au premier lancement, vérifier l’absence de données réelles dans l’accueil et la présence de la base et des répertoires créés. Les installations suivantes peuvent utiliser une base existante en plaçant à la racine un `base_locale.txt` en UTF-8 dont la première ligne contient le chemin absolu local, sans guillemets. Le dossier indiqué doit déjà contenir `hub.sqlite`. Si la base est déplacée hors de `hub/`, y fournir aussi les tables `references/` retenues.

## Lancement quotidien et données

Double-cliquer sur `serveur.bat` et garder la fenêtre du serveur ouverte. Si l’ouverture du navigateur est refusée par le poste, ouvrir manuellement `http://127.0.0.1:5005/` après avoir vérifié que le serveur a démarré. Pour arrêter Monolithe, enregistrer les saisies, puis utiliser **Ctrl+C** dans la fenêtre du serveur. Relancer le fichier batch après une mise à jour du logiciel.

Par défaut, les données se trouvent dans `hub/` à la racine du lot. Elles comprennent `hub.sqlite`, `archive/`, `photos/`, `arrivee/`, `rejets/` et `index.json`. Une configuration `base_locale.txt` redirige cet ensemble. Faire valider les droits d’accès, le chiffrement et la sauvegarde par la DSI. Vérifier également la restauration des archives et des clichés dans une base de recette.

## Points à valider par la DSI

| Point | Contrôle attendu |
| --- | --- |
| Exécution en session standard | Autoriser, selon la politique du poste, les fichiers batch, CPython, les exécutables de l’environnement virtuel et les bibliothèques nécessaires, dont les extensions natives de Pillow. Faire traiter un blocage AppLocker, App Control ou EDR par la DSI. [Règles de scripts AppLocker](https://learn.microsoft.com/en-us/windows/security/application-security/application-control/app-control-for-business/applocker/script-rules-in-applocker) · [Contrôle des scripts avec App Control](https://learn.microsoft.com/en-us/windows/security/application-security/application-control/windows-defender-application-control/design/script-enforcement) |
| Droits sur les fichiers | Autoriser la lecture du lot et l’écriture dans `.venv-windows` et la base locale. Valider le répertoire de sauvegarde et les droits des utilisateurs habilités. |
| Boucle locale | Vérifier l’écoute sur `127.0.0.1:5005` et l’accès navigateur à cette adresse. Le lanceur ne crée aucune règle de pare-feu, n’écoute pas sur le réseau et n’installe aucun service. Le hub ne comporte pas de compte applicatif. La protection des dossiers dépend aussi des accès au poste et aux fichiers. |
| Hors ligne | Préparer et transférer les roues et le Python par un canal approuvé. Vérifier un premier lancement et un redémarrage sans Internet. Le hub ne requiert aucun service cloud pour la saisie, le stockage et le compte rendu. |
| Navigateur et Word | Contrôler l’association par défaut, l’accès à l’URL locale, le presse-papiers et le collage enrichi vers Word. Appliquer le circuit local approuvé pour les `.docx`. |

En cas d’erreur de port, vérifier quel processus occupe 5005 avec `netstat -ano | findstr :5005`. Si Monolithe est déjà lancé, utiliser sa fenêtre existante. Si le port est réservé ou utilisé par un autre service, faire arbitrer le conflit par la DSI. Aucun réglage de sécurité Windows ne doit être modifié pour la recette.

## Recette sur un poste vierge

1. Noter l’édition et le build de Windows, l’architecture, la version de Python et celles des navigateurs et de Word. Utiliser une session standard, le lot approuvé et un chemin contenant des espaces et des accents, par exemple `C:\Applications locales\Recette Bordeaux É`.
2. En conditions hors ligne, double-cliquer sur `serveur.bat`. Vérifier la création de `.venv-windows\Scripts\python.exe`, l’installation des roues locales et l’ouverture automatique du navigateur sur le port 5005. Dans `netstat`, vérifier que l’écoute de Monolithe est limitée à `127.0.0.1:5005`.
3. Créer un dossier fictif, par exemple `DEMO-RECETTE-WIN-001`. Saisir et sauvegarder le formulaire administratif, puis un module placentaire. Rouvrir le dossier et comparer les champs enregistrés.
4. Dans l’onglet **Compte rendu**, sélectionner le gabarit pertinent et produire un brouillon. Utiliser **Copier**, coller dans le Word de bureau et enregistrer un `.docx`. Vérifier le texte, les tableaux et les accents après réouverture du fichier. Répéter le parcours dans l’autre navigateur.
5. Pendant que Monolithe tourne, double-cliquer une seconde fois sur le lanceur. Vérifier le message de port indisponible et le maintien de la première session. Arrêter normalement le serveur, vérifier que le port est libéré, relancer et rouvrir le dossier fictif. Le second démarrage doit réutiliser l’environnement et les données, Internet restant indisponible.
6. Sur un lot de recette distinct, essayer un dépôt de roues manquant ou incompatible. Vérifier que le diagnostic apparaît, puis remettre le lot validé. Consigner les résultats et les éventuels blocages de politique avant l’ouverture à l’usage clinique.
