# Basket Team tracker

Application autonome : ouvrir `basket-equipes-autonome.html`, ou servir le dossier avec `python3 -m http.server 8000`. `index.html` redirige vers l’application pour GitHub Pages.

## Licence

Le code et le site sont réservés à l’usage privé et non commercial. La licence combine le texte MIT, Commons Clause v1.0 et une condition qui interdit aussi l’usage commercial interne à une entreprise. Le texte intégral est consultable en bas du site et dans le dépôt. [Licence complète](LICENSE)

## Onglets de l’application

- **Accueil**, disponible en V5, présente le suivi de l’équipe active et donne accès aux actions courantes.
- **Entraînement** regroupe la sélection des présents, les moteurs de génération et la composition des équipes.
- **Match** permet de préparer et d’enregistrer une équipe pour un match.
- **Statistiques** donne accès aux présences et aux cartes des relations, avec un sélecteur **Entraînement / Match**.
- **Effectif** permet de filtrer les joueurs par équipe et d’ouvrir une fiche en cliquant sur le cadre du joueur. La fiche affiche le total des participations, le nombre et le taux de présence pour chaque jour sélectionné dans **Configuration**, la dernière participation et jusqu’à cinq coéquipiers fréquents.
- **Configuration** permet de créer des équipes et regroupe les réglages de l’IA et le choix des jours affichés dans les statistiques d’entraînement. Le bouton pour générer les équipes avec l’IA se trouve dans **Entraînement**.

## Interface et apparence

Dans **Configuration → Interface et apparence**, choisissez l’interface V4 ou V5, la palette classique ou sportive et le mode clair, sombre ou automatique. Les choix s’appliquent immédiatement. L’équipe, l’onglet et les formulaires en cours sont conservés. Une fois la V5 activée, la prochaine ouverture de l’application arrive sur **Accueil**.

**Rétablir l’apparence par défaut** rétablit la V4, la palette classique et l’affichage historique, clair pour l’application et adapté au système pour la cartographie de proximité. Le mode **Automatique** suit le système sur tous les écrans. La V5 et la palette sportive utilisent aussi ce mode tant qu’aucun mode d’affichage n’a été choisi. Les couleurs choisies pour les équipes générées sont indépendantes de la palette de l’application.

Les deux interfaces partagent le même document HTML, les formulaires, la logique métier et le stockage. Le bloc de présentation applique les styles par attributs et déplace les contrôles existants dans les options avancées. Les icônes SVG et les styles sont intégrés au document autonome. Les choix d’apparence et les derniers paramètres de composition de la V5 sont conservés séparément dans `basket-appearance-v1` et `basket-training-options-v1`. Le fichier JSON de sauvegarde conserve le format version 2.

### Tableau de bord V5

La période va de la première à la dernière activité enregistrée pour l’équipe active. La moyenne des présents utilise toutes ses séances. L’assiduité rapporte les présences des joueurs de l’effectif actuel au produit du nombre de joueurs actuels par le nombre de séances enregistrées. Les huit dernières séances sont représentées avec leur date, leur jour et leur nombre de présents.

Un joueur figure dans les points d’attention s’il a déjà participé, que sa dernière présence date d’au moins 21 jours et qu’une séance de l’équipe a eu lieu dans les 21 derniers jours. Les licences à vérifier regroupent les statuts **Pas fait** et **En cours**. Trois binômes au maximum sont suggérés à partir de six séances ou plus où au moins deux joueurs ont été affectés dans une composition. Pour chaque binôme, les deux joueurs doivent avoir été affectés dans au moins quatre séances comparables et avoir joué ensemble dans une composition au maximum. L’absence d’activité est signalée à partir de l’historique lisible. L’application ne peut pas déterminer si un fichier de sauvegarde a été conservé ailleurs.

### Entraînement V5

Le parcours se déroule en trois étapes. **Présences** permet de chercher les joueurs et de les sélectionner. **Composition** affiche la répartition prévue et regroupe le moteur et la priorité dans **Options avancées**. **Validation** rassemble les cartes d’équipe, les transferts, la copie et l’enregistrement. Les présences et la composition restent disponibles lorsque vous revenez à une étape précédente.

La comparaison utilise les moyennes des profils actuellement affectés aux équipes. Les notes et le radar se lisent sur une échelle de 0 à 5. L’échelle de taille va de 130 à 230 cm et s’étend si une moyenne historique dépasse cet intervalle. La synthèse indique l’écart d’effectif, considère les niveaux moyens comme comparables si l’écart est inférieur à 0,25 point et signale une compétence si la meilleure moyenne dépasse la suivante d’au moins 0,4 point. Les équipes vides restent visibles avec des valeurs manquantes.

## Plusieurs équipes

Créez vos équipes dans **Configuration**, puis cochez les équipes du joueur dans sa fiche. Le profil est partagé entre ses équipes. Le champ **Licence** propose **Pas fait**, **En cours** et **Faite**.

Dans **Configuration**, **Renommer** conserve les rattachements et l’historique de l’équipe. **Supprimer** retire l’équipe, ses séances et ses matchs après confirmation. Les fiches des joueurs et leurs autres rattachements sont conservés.

Le sélecteur **Équipe active**, à côté des boutons d’import et d’export, choisit l’équipe pour l’entraînement, les matchs et les statistiques. Les présences d’entraînement, les séances et les matchs sont propres à chaque équipe. Deux équipes peuvent enregistrer une séance à la même date. Les participations passées restent dans l’historique de leur équipe lorsque vous modifiez les rattachements d’un joueur. Le changement d’équipe réinitialise la composition et les formulaires de séance ou de match en cours.

Le filtre dans **Effectif** s’applique aussi aux participations de la fiche du joueur. Avec **Toutes les équipes**, la fiche regroupe ses participations et calcule les taux sur les séances des équipes auxquelles il est rattaché ou dans lesquelles il a déjà participé.

## Postes des joueurs

Chaque fiche comporte un poste principal unique : 1 (meneur), 2 (arrière), 3 (ailier), 4 (ailier fort), 5 (pivot). Les postes secondaires sont facultatifs, en sélection multiple, et ne peuvent pas répéter le poste principal. Un poste principal est demandé lors de l’ajout d’un joueur. Les fiches historiques peuvent conserver leur poste non renseigné et restent utilisables dans la génération.

## Compatibilité JSON

Le format d’export 2 conserve les champs `primaryPosition` et `secondaryPositions`, ainsi que le champ historique `positions`, avec le poste principal en premier.

Les anciens tableaux de joueurs, objets version 1 et données du navigateur sont migrés à la lecture : le premier poste valide de `positions` devient le principal, les suivants deviennent secondaires. Sans poste, le principal reste `null` et les secondaires `[]`. Les nouveaux champs explicites priment sur `positions`. Les postes invalides et les doublons sont ignorés ; le principal est retiré des secondaires. Il n’est pas nécessaire de réexporter les anciens JSON avant de les importer.

## Versions du moteur

Le moteur 4.0 est sélectionné par défaut à l’ouverture du site. Le sélecteur « Version du moteur » choisit l’algorithme de la prochaine génération locale, y compris « Nouvelle répartition ». Le résultat indique le moteur utilisé, même après un déplacement manuel. Changer le sélecteur ne recalcule pas une composition existante et ne concerne pas les appels IA.

- **Moteur v4.0** répartit les joueuses présentes avec au plus une joueuse d’écart entre équipes. Les effectifs restent équilibrés. Le moteur applique ensuite les critères de la version 3.0 aux répartitions qui respectent ces deux contraintes.
- **Moteur v1.0** : calcul historique et priorités historiques conservés, avec uniquement le poste principal utilisé pour l’équilibrage des postes. Les secondaires sont ignorés.
- **Moteur v3.0** : reprend les trois priorités du moteur 2.0 et ajoute au premier score l’équilibre du jeu en équipe (moyenne des tendances et proportions de chaque profil extrême). Il favorise leur répartition entre équipes sans valoriser une extrémité par rapport à l’autre. Si tous les joueurs sont équilibrés, ses scores sont identiques à ceux du moteur 2.0.
- **Moteur v2.0** : ordre fixe de comparaison des compositions : (1) taille et six compétences, (2) niveau global et répartition des postes principaux, (3) couverture complémentaire permise par les secondaires et répartition de ces derniers. Le sélecteur historique de priorité est désactivé pour ce moteur.

V2 compare ces trois scores dans l’ordre, sans somme pondérée entre priorités : un gain sur un critère de rang inférieur ne compense pas une dégradation d’un critère supérieur (tolérance numérique de 1e-9). Les critères utilisent les écarts entre moyennes d’équipe ; la taille est normalisée par 20 cm et chaque compétence par un point, avec un poids égal pour les six compétences. La couverture des postes attribue au plus un poste à chaque joueur. La recherche utilise plusieurs tirages et améliorations par échanges ; elle ne garantit pas l’optimum global. Tous les présents sont répartis une fois et les effectifs diffèrent au maximum d’un joueur avant ajustement manuel.

Les quatre versions sont enregistrées dans `ENGINES`. Les moteurs 3.0 et 4.0 partagent le même calcul des critères d’équilibrage. Pour les évolutions futures, ajouter une version indépendante plutôt que remplacer les moteurs disponibles. Le contrat est `{present, count, priority}` en entrée et `{teams, bench, source: 'local'}` en sortie. L’interface ajoute `engineVersion`.

## Ajustements manuels

Après une génération locale ou IA, faites glisser un joueur vers une autre équipe ou choisissez sa destination dans le menu à côté de son nom. Les joueurs sont affichés par poste principal (1 à 5, postes non renseignés en dernier), y compris dans la copie. La synthèse sous chaque nom présente le niveau global en toutes lettres, la taille en cm, le genre et le nom du poste principal. Les effectifs et statistiques s’actualisent après chaque déplacement. **Copier les équipes** utilise la composition affichée. Les déplacements sont libres, même si une équipe devient vide ou les effectifs inégaux. Une nouvelle génération remplace les ajustements. Cliquez sur **Enregistrer la composition** pour l’ajouter au suivi.

## Vérifications

Avec Playwright Python et Chromium installés :

```sh
python3 tests/check_teammates.py
python3 tests/check_proximity.py
python3 tests/check_history.py
python3 tests/check_squads.py
python3 tests/check_teamwork.py
python3 tests/check_positions.py
python3 tests/check_manual_teams.py
python3 tests/check_engine_versions.py
python3 tests/check_v5.py
```

Les tests utilisent `/usr/bin/chromium`. Ils vérifient la migration des formats historiques, les postes principaux et secondaires, la persistance, l’export et le réimport, les quatre moteurs, l’ordre de priorité v2, les effectifs incomplets, les déplacements et l’affichage mobile. Les tests simulent les appels IA sans clé réelle. La comparaison avec le moteur historique utilise des joueurs ayant chacun un seul poste principal.

Après une modification du JavaScript dans le fichier HTML autonome, lancez `python3 tools/update_csp.py` pour actualiser les empreintes des scripts autorisés par la politique de sécurité du navigateur.

Le test V5 vérifie les combinaisons d’apparence, la conservation des brouillons, les flux métier et les largeurs de 320 à 1920 px. Ajoutez `--screenshots /chemin/vers/captures` pour enregistrer les vues avec des données fictives.

## Suivi des versions

La version de l’application est affichée en haut du site (`appVersion` dans `basket-equipes-autonome.html`). Pour chaque nouvelle version, mettre à jour ce libellé et ajouter une entrée dans [CHANGELOG.md](CHANGELOG.md). La version de l’application (5.0.0), le choix de l’interface (V4 ou V5), les versions des moteurs (1.0, 2.0, 3.0 et 4.0) et la version du format JSON (2) sont indépendants.

## Couleurs des équipes (1.5.2)

Chaque carte d’équipe propose la palette noir, blanc, bleu, jaune, violet et vert, ainsi qu’un sélecteur de couleur personnalisée. Les valeurs initiales suivent cet ordre : les deux premières équipes sont donc noires et blanches. Les couleurs restent attachées aux numéros d’équipe lors des transferts et des nouvelles répartitions dans la session. Elles sont réinitialisées au rechargement de la page.

## Jeu en équipe (1.6)

La fiche de chaque joueur comporte une jauge à trois niveaux (**−1 · Moins de passes**, **0 · Équilibré**, **1 · Trop de passes**). La valeur est conservée lors des modifications, des rechargements et des exports JSON dans le champ numérique `teamwork`. Les fichiers JSON et les données locales qui ne comportent pas ce champ reçoivent automatiquement la valeur `0`. Les valeurs invalides sont également ramenées à `0`.

Seul le nouveau moteur local **3.0** tient compte de cette caractéristique. Les calculs des moteurs **1.0 et 2.0** sont inchangés et l’ignorent. Les consignes de l’option IA décrivent également ce nouveau champ.

## Statistiques et suivi des séances

Dans **Entraînement**, cliquez sur **Enregistrer la composition** pour l’ajouter à la séance du jour après avoir généré et, si besoin, ajusté les équipes. Si une séance existe déjà, **Ajouter à la séance** conserve ses compositions et réunit les listes de présents. **Remplacer la séance** enregistre la composition et les présents actuels à la place des données du jour. Le bouton demande de régénérer les équipes si les présences actuelles diffèrent de la composition affichée.

Dans **Statistiques**, sélectionnez une date, puis la composition à consulter ou modifier. Chaque joueur compte une fois dans les présences de la séance. Pour les coéquipiers fréquents, une paire compte une fois dès qu’elle a joué dans la même équipe dans au moins une composition de la séance.

Dans **Statistiques**, choisissez **Créer une séance manuellement**, renseignez la date et ajoutez les présents depuis l’effectif de l’équipe active. La composition des équipes pendant la séance est facultative. Enregistrez la séance pour l’ajouter à l’historique et à l’export JSON. Si l’équipe a déjà une séance à cette date, ouvrez-la pour la corriger.

L’onglet **Statistiques** affiche les données de l’équipe active.

- Une courbe colorée par jour de la semaine sélectionné, avec un point par séance et des repères pour les débuts de semaine et de mois.
- La moyenne des présents par jour de la semaine et le nombre de séances pris en compte.
- Un tableau de classement des joueurs, du plus au moins présent, avec le rang et le nombre total de participations. Les égalités sont départagées par nom. Les joueurs actuels sans présence sont affichés à zéro ; les anciens participants restent visibles même s’ils ont quitté l’effectif. Les noms courants sont utilisés pour les joueurs de l’effectif, et les derniers noms enregistrés pour les autres. L’identité est suivie par identifiant de joueur, pas par nom.
- Un éditeur de séance : sélection du jour, modification de la date, du nom historique des joueurs et de leur affectation ; ajout/retrait de participants depuis l’effectif ; ajout, renommage, changement de couleur ou suppression d’équipes ; suppression de la séance entière. Les modifications sont appliquées avec **Enregistrer les modifications**. Supprimer une équipe garde ses joueurs présents, sans affectation. Retirer un joueur ou supprimer une séance recalcule les graphiques.

Le classement ajoute un pourcentage pour chaque jour affiché. Par exemple, trois participations sur quatre séances du mercredi donnent 75 %. Sur mobile, la colonne des noms reste visible lorsque vous faites défiler le tableau horizontalement. Cliquez sur l’en-tête **Participations** ou sur un jour pour trier par cette colonne. Cliquez à nouveau pour inverser l’ordre. La moyenne et les pourcentages affichent un tiret pour les jours sans séance. Les sept jours sont affichés par défaut. La sélection dans **Configuration** s’applique au graphique, à sa légende, aux moyennes et aux colonnes de pourcentage. Elle est enregistrée dans le navigateur et restaurée à l’import d’une sauvegarde qui la contient.

Les corrections portent sur l’historique des séances. L’effectif, la sélection des présents et les compositions en cours se gèrent dans les onglets **Effectif** et **Entraînement**.

### Sauvegarde et compatibilité

L’export `basket-joueurs.json` contient toutes les équipes, leurs joueurs, les séances, les matchs et les jours sélectionnés.

```json
{
  "version": 2,
  "squads": [{ "id": "u18", "name": "U18" }],
  "players": [],
  "sessions": [],
  "matches": [],
  "statisticsWeekdays": [0, 2, 4]
}
```

Chaque joueur a une liste de rattachements `squadIds`, une sélection de présence `presentSquadIds` et un `licenseStatus` parmi `notStarted`, `inProgress` et `completed`. Sans statut renseigné, la licence est **Pas fait**.

Chaque séance comporte `id`, `squadId`, `date` (`YYYY-MM-DD`), `savedAt`, `players` (copies des participants) et `compositions`. Chaque composition contient ses propres équipes (`teams` avec `id`, `name`, `color` et `playerIds`), ses joueurs non affectés (`bench`) et ses informations de génération. Une équipe peut avoir une séance par date. Un joueur peut être affecté une fois dans chacune de ses compositions. Un joueur retiré de l’effectif reste dans l’historique.

- Les anciens fichiers sans liste d’équipes proposent de créer une équipe ou d’en choisir une. Les joueurs sont rattachés à cette équipe, ainsi que l’historique fourni. Les autres équipes gardent leurs joueurs et leur historique. Les anciennes données déjà enregistrées dans le navigateur sont rattachées à **Effectif historique**.
- Si certaines séances ou certains matchs d’une sauvegarde n’ont pas d’équipe, choisissez leur équipe de destination dans la fenêtre d’import. Les activités déjà rattachées conservent leur équipe.
- Les champs `sessions` et `matches` remplacent l’historique correspondant. Un tableau vide efface cet historique. Un champ omis conserve l’historique local. Pour un fichier ancien, ce remplacement porte uniquement sur l’équipe de destination.
- `statisticsWeekdays` contient les jours sélectionnés, de `0` pour lundi à `6` pour dimanche. Une liste vide masque tous les jours. Un fichier sans ce champ conserve le réglage actuel.
- Un historique de séances ou de matchs invalide, ou une sélection de jours invalide, bloque l’import entier.
- Les équipes d’une ancienne séance sans champ `compositions` sont regroupées dans une composition lors de l’import.

Les séances et les matchs sont conservés dans les clés locales `basket-sessions-v2` et `basket-matches-v1`. Exportez régulièrement le JSON pour sauvegarder les données du navigateur.

## Matchs

Dans **Match**, renseignez la date et l’équipe adverse, sélectionnez l’effectif, puis choisissez un titulaire pour chacun des cinq postes. Les autres joueurs sélectionnés apparaissent parmi les remplaçants. Cliquez sur **Enregistrer le match** pour l’ajouter à l’historique, puis sur **Nouveau match** pour en préparer un autre. Plusieurs matchs peuvent être enregistrés le même jour.

Dans **Statistiques**, choisissez **Match** pour afficher les présences par date, la présence moyenne par match, le classement par nombre de matchs et la carte des relations de l’équipe active. Chaque titulaire et chaque remplaçant compte une fois par match. Les liens entre coéquipiers reposent sur leur sélection pour le même match. **Gérer les matchs** permet de retrouver la composition, de la modifier dans **Match** ou de supprimer l’enregistrement.

Chaque match contient `id`, `squadId`, `date`, `opponent`, `players` (copies des profils), `starters` (identifiants dans l’ordre des postes 1 à 5) et `substitutes` (identifiants des remplaçants).

## Cartographie de proximité des joueurs

Dans **Statistiques → Entraînement**, la **Carte globale** représente la proximité des joueurs par la distance entre leurs bulles. L’indicateur **Nombre** ou **Jaccard** règle la projection MDS à partir des présences aux séances. Le placement privilégie légèrement le centre pour les joueurs les plus assidus, puis écarte les bulles qui se chevauchent. La carte se recalcule avec les filtres. L’aire des bulles représente le nombre de présences et leur couleur le taux d’assiduité sur la période. Les joueurs sans présence figurent dans une zone dédiée.

Sélectionnez un joueur pour ouvrir la **Carte orbitale**. Le taux de présence partagée divise les séances communes par le nombre de présences du joueur central. Pour **Même équipe**, seuls les joueurs ayant au moins une composition exploitable avec le joueur central sont affichés. Une composition est exploitable si les deux joueurs y sont affectés à une équipe. Une bulle marquée « 2/1 » indique que les joueurs ont été coéquipiers dans deux compositions lors d’une seule séance. Une séance compte une seule fois dès qu’elle contient une composition exploitable, même si les joueurs y étaient adversaires.

Les deux vues partagent les filtres de dates inclusives, de jour et de présences minimales. Les boutons de zoom, le glisser-déplacer et les flèches du clavier permettent de parcourir la carte. Le survol, le focus et la sélection donnent accès aux valeurs exactes.
