# Publier une version de Monolithe Bordeaux

Le développement se poursuit dans le dépôt privé. Le fork public présente la version partagée. Les deux dépôts conservent le lien avec le projet de Rémi. [Monolithe Foeto](https://github.com/RemiMathevet/Monolithe_Foeto)

## Préparer puis publier

1. Vérifier la version privée sur des dossiers fictifs. Relire les fichiers, les captures et les exemples destinés au public. Relever le SHA complet du commit validé de la branche privée **monolithe-bordeaux**.
2. Dans le fork public, ouvrir **Actions**, puis **Publication de Monolithe Bordeaux**. Cliquer sur **Run workflow**, sélectionner la branche **monolithe-bordeaux**, renseigner le SHA et laisser **Comparer la version sans publier** coché.
3. Vérifier le résultat de la simulation. Relancer avec le même SHA et décocher la simulation pour publier.
4. Pour préparer une release, renseigner un tag comme **bordeaux-v1.2.0** et les notes destinées aux lecteurs. L’option **Conserver la release en brouillon** permet la relecture dans GitHub avant de la rendre publique.

Le circuit copie un instantané des fichiers et crée, si son contenu change, un commit dont le parent est la pointe publique actuelle. Les commits intermédiaires du dépôt privé restent dans ce dépôt. Si quelqu’un a avancé la branche publique pendant le traitement, le push est rejeté. Refaire une simulation après avoir vérifié ces changements.

## Accès du circuit

L’environnement GitHub Actions **publication-bordeaux** est réservé à la branche **monolithe-bordeaux**. Il contient la clé de déploiement en lecture seule du dépôt privé. Le jeton GitHub du workflow permet l’écriture dans le fork public pendant l’exécution. Le script vise explicitement la branche publique **monolithe-bordeaux**. La clé de lecture est gérée dans les paramètres GitHub et peut être renouvelée depuis les clés de déploiement du dépôt privé.

Si la publication du contenu réussit et que la création de la release échoue, vérifier la branche publique puis relancer avec le même SHA et le même tag. Un instantané déjà publié ne crée pas de commit supplémentaire.
