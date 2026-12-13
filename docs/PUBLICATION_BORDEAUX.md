# Publier une version de Monolithe Bordeaux

Le dépôt privé héberge le développement et les deux actions de publication. Le fork public présente la version partagée. [Monolithe Foeto](https://github.com/RemiMathevet/Monolithe_Foeto)

## Préparer puis publier

1. Vérifier la version privée sur des dossiers fictifs. Relire les fichiers, les captures et les exemples destinés au public. Relever le SHA complet du commit validé de la branche privée **monolithe-bordeaux**.
2. Dans le dépôt privé, ouvrir **Actions → Vérifier l’alignement privé/public**, puis **Run workflow**. Sélectionner la branche **monolithe-bordeaux** et renseigner le SHA. Le dernier commit de la branche est utilisé si le champ reste vide.
3. Lire le récapitulatif et la liste des changements dans le journal. Revoir les fichiers et les exemples destinés au public. Copier l’empreinte affichée.
4. Toujours dans le dépôt privé, ouvrir **Actions → Publier Monolithe Bordeaux**. Indiquer le même SHA et l’empreinte, puis confirmer la relecture de confidentialité. Si la pointe publique ou le contenu à publier a changé, relancer la vérification.

Une fois le commit publié, l’onglet **Releases** du fork permet de préparer manuellement un brouillon de release en ciblant ce commit.

Le circuit copie un instantané des fichiers et crée, si son contenu change, un commit dont le parent est la pointe publique actuelle. Les commits intermédiaires du dépôt privé restent dans ce dépôt. Si quelqu’un a avancé la branche publique pendant le traitement, le push est rejeté. Refaire une simulation après avoir vérifié ces changements.

## Accès du circuit

La vérification privée lit les deux arbres et contrôle les fichiers destinés à la publication. Elle n’utilise aucun accès en écriture. La publication privée refait les contrôles avant d’utiliser sa clé dédiée au fork public pour pousser sur **monolithe-bordeaux**. Les deux actions se déclenchent manuellement depuis la branche privée **monolithe-bordeaux**, par le compte propriétaire. La clé est gérée dans les secrets de l’environnement GitHub Actions **publication-fork**, réservé à cette branche, et dans les clés de déploiement du fork public.

L’ancien workflow du fork public est désactivé. Sa clé de lecture du dépôt privé et son secret GitHub Actions ont été révoqués. Un instantané déjà publié laisse la branche publique à son commit actuel.
