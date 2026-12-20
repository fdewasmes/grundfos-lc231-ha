# Grundfos LC231 pour Home Assistant

Intégration personnalisée, locale et **exclusivement en lecture**, pour superviser
un contrôleur de relevage Grundfos LC 231 à deux pompes via Bluetooth Low Energy
(BLE), sans MQTT ni cloud Grundfos.

**Version archivée : 0.1.1 — 20 décembre 2026.** Première installation réelle :
Home Assistant OS 18.4, Core 2026.12.2, Python 3.14 sur Raspberry Pi.
Le contrôleur interrogé est un LC231/2/1-9,0/DOL/EU. Les premières lectures,
l'installation et le dashboard ont fonctionné. Une interruption Bluetooth est
aussi survenue ; la stabilité de longue durée reste à évaluer.

> Projet expérimental et indépendant de Grundfos et de Home Assistant.
> Il ne remplace ni la régulation locale, ni la sonde, ni les protections locales,
> ni les alarmes du contrôleur. Aucune commande de pilotage ne peut être envoyée par
> les entités de cette intégration. Les notifications HA sont un complément
> de supervision, pas un dispositif de sécurité certifié.

## 1. Objectifs

- Visualiser la hauteur d'eau, les seuils configurés et les alarmes/avertissements.
- Distinguer les démarrages, le temps de fonctionnement cumulé et la
  consommation électrique de chaque pompe.
- Observer l'évolution du temps de fonctionnement par cycle pour repérer
  une éventuelle dégradation progressive des performances.
- Calculer les démarrages par heure et par jour à partir des compteurs cumulés.
- Alerter un téléphone en cas d'alarme ou de perte prolongée de supervision.

Les mesures sont obtenues par analyse empirique des réponses GENIbus de ce
modèle, en s'appuyant sur la bibliothèque
[grundfos-ble 0.6.0](https://pypi.org/project/grundfos-ble/0.6.0/) et sa
[documentation du protocole](https://github.com/83noit/grundfos-ble/blob/main/docs/protocol.md).
Ce travail amont concerne principalement d'autres familles de pompes ;
les objets LC231 sont vérifiés séparément dans ce projet.

Pour les détails, voir **[analyse GENIbus, trames et offsets](docs/GENIBUS.md)** et
**[validation, limites et pistes de recherche](docs/VALIDATION.md)**.

## 2. Installation manuelle

### Prérequis

- Home Assistant avec Bluetooth fonctionnel et un adaptateur capable de
  se connecter au périphérique BLE (pas seulement de recevoir ses publicités).
- Accès au dossier de configuration HA (par exemple via Samba ou SSH).
- Adresse BLE du LC231 ; elle est saisie dans l'interface et n'est pas
  codée en dur dans le dépôt.
- Une sonde de niveau et un LC231 configurés normalement.
- La bibliothèque Python `grundfos-ble==0.6.0` est installée automatiquement
  par HA via le manifeste. Ne pas installer manuellement une autre version
  dans le conteneur Core.

### Procédure

1. Télécharger le dépôt ou l'archive, puis copier
   `custom_components/grundfos_lc231/` dans le dossier
   `/config/custom_components/` de HA.
2. Fermer/déconnecter Grundfos GO Remote et arrêter toute boucle de lecture
   externe ou ancienne publication MQTT utilisant le même contrôleur.
3. Redémarrer Home Assistant Core.
4. Dans **Paramètres → Appareils et services → Ajouter une intégration**,
   chercher **Grundfos LC231**.
5. Renseigner l'adresse BLE du contrôleur. Intervalle de lecture recommandé :
   **60 secondes**, configurable de 30 à 600 secondes dans les options.
6. La première lecture doit réussir pour que les entités apparaissent.
   L'intégration utilise un identifiant unique basé sur l'adresse du
   contrôleur, pour éviter de créer deux entrées pour le même appareil.
7. Vérifier la cohérence du niveau, des alarmes et des compteurs avec Grundfos
   GO, en utilisant les deux interfaces successivement.

Pour mettre à jour : sauvegarder HA, remplacer uniquement le dossier
`custom_components/grundfos_lc231`, puis redémarrer Core. Les entités et leurs
historiques sont généralement conservés tant que leurs identifiants uniques
ne changent pas. Ne pas écraser les autres intégrations.

Cette version est une distribution personnalisée installable manuellement ;
elle n'est pas publiée dans le catalogue HACS/Marketplace. Aucun auto-discovery
des autres modèles Grundfos n'est activé.

## 3. Architecture

```mermaid
flowchart LR
    LC["LC231 : régulation autonome + 2 pompes"]
    BLE["BLE / GENIbus via grundfos-ble"]
    CO["DataUpdateCoordinator Home Assistant"]
    DE["Décodeur des objets"]
    CT["Détection des groupes de cycles"]
    EN["Entités et Recorder HA"]
    DA["Dashboard / notifications"]
    LC -->|"Réponses aux GET"| BLE --> CO --> DE --> CT --> EN --> DA
```

| Fichier | Responsabilité |
|---|---|
| `manifest.json` | Dépendances, Bluetooth, version 0.1.1, configuration UI |
| `config_flow.py` | Adresse BLE et intervalle ; options de rechargement |
| `coordinator.py` | Récupération du périphérique connectable via Bluetooth HA, ouverture de session, lecture séquentielle des 7 objets, fermeture de session |
| `decoder.py` | Validation des tailles, conversion des données big-endian, compteurs |
| `cycles.py` | Estimation conservative de groupes de cycles et moyenne pondérée de 7 jours |
| `entity.py` | Identité, rattachement au périphérique et disponibilité coordonnée |
| `sensor.py` | Capteurs numériques, classes d'état et attributs de diagnostic |
| `binary_sensor.py` | Alarmes et avertissements comme indicateurs de problème |
| `__init__.py` | Cycle de vie du config entry et des plateformes |

Une session est ouverte à chaque interrogation ; le coordinateur lit les
objets `90/3, 90/0, 88/0, 88/11, 87/1, 93/1, 93/2` et appelle
`get_object` uniquement. La connexion est fermée dans un bloc `finally`
et les lectures sont espacées de 150 ms. Un délai de 50 s encadre l'interrogation,
avec un délai de déconnexion de 12 s. En cas d'échec, HA rend les entités
indisponibles, plutôt que d'inventer une valeur nulle. L'intervalle réel
entre mesures peut donc dépasser le réglage de polling nominal.

Le transport exploite l'adaptateur connectable retourné par Home Assistant.
Le fonctionnement a été observé via Bluetooth HA ; la sélection précise
de l'adaptateur et la bascule automatique entre proxies distants n'ont pas
été validées sur ce LC231. Voir la
[documentation Bluetooth pour intégrations HA](https://developers.home-assistant.io/docs/core/bluetooth/).

## 4. Entités

Les identifiants ci-dessous sont les préférences définies par le code.
Home Assistant peut les modifier en cas de collision/renommage.
Toutes les entités de mesure sont dans le domaine `sensor`. Pour les
deux pompes, remplacer `pN` par `p1` ou `p2`.

| Identifiant (après `sensor.grundfos_lc231_`) | Unité | Signification |
|---|---:|---|
| niveau | cm | Niveau de la cuve ; attribut `seuils_cm` |
| energie | kWh | Énergie totale |
| pN_energie | kWh | Énergie cumulée de la pompe |
| pN_demarrages_total | — | Compteur cumulé de démarrages |
| pN_duree_totale | h | Durée cumulée de fonctionnement |
| pN_dernier_cycle | s | Dernière durée rapportée par le LC231 |
| pN_duree_moyenne | s | Durée cumulée / démarrages cumulés (historique global) |
| pN_demarrages_intervalle | — | Différence de compteurs entre deux lectures |
| pN_duree_cycle_observe | s | Durée moyenne du groupe de cycles accepté à cette lecture |
| pN_duree_moyenne_7j | s | Moyenne pondérée des groupes acceptés sur 7 jours |

Deux capteurs binaires : `binary_sensor.grundfos_lc231_alarme` et
`binary_sensor.grundfos_lc231_avertissement`. Leur attribut `mots_bruts`
contient les mots non nuls de la réponse ; il ne s'agit pas d'une liste de
codes causes déjà décodée. Le capteur est `on` en présence d'au moins
un mot non nul, `off` sinon, `unavailable` si la lecture échoue.

Les entités `pN_demarrages_1h`, `pN_compteur_brut_6` et
`pN_duree_brute_12` sont des **diagnostics désactivés par défaut** :
leur sens exact n'est pas suffisamment établi. L'attribut
`decodage_experimental` distingue également les mesures hypothétiques
ou dérivées.

Les compteurs cumulés utilisent la classe d'état `total_increasing`.
Le Recorder HA peut fournir des variations historiques par heure et par jour.
Les dates des démarrages sont approximatives (date du relevé BLE).
Un compteur à zéro n'est pas l'équivalent d'une absence de données :
les valeurs indéterminées restent inconnues.

## 5. Comment sont calculées les durées

Soit S le nombre cumulé de démarrages et T le temps cumulé de fonctionnement
(en secondes), lus directement dans 93/1 ou 93/2.

- Nombre de démarrages entre relevés : ΔS = S(n) - S(n-1).
- Durée supplémentaire : ΔT = T(n) - T(n-1).
- Durée moyenne historique : T/S si S > 0.
- Pour chaque pompe, les ΔS positifs et ΔT associés sont accumulés jusqu'à
  une lecture suivante stable, puis forment un groupe.
- Si le groupe ne contient qu'un seul démarrage, ΔT doit correspondre
  à la dernière durée LC231 à ±1 seconde (et cette durée doit être positive).
- Pour plusieurs démarrages rapprochés, le groupe n'est pas fractionné
  artificiellement : une observation vaut ΔT / ΔS et contient ΔS cycles.
- Remise à zéro, valeurs décroissantes, groupe trop ancien, intervalles sans
  lecture de plus de max(3 × intervalle nominal, 300 s) : groupe exclu de la
  tendance. Aucun démarrage n'est inventé au premier relevé.

La moyenne sur 7 jours est **pondérée par le nombre de cycles** :
somme des durées des groupes / somme de leurs nombres de démarrages.
Par exemple, 1 cycle de 8 s et un groupe de 2 cycles en 40 s donnent
(8 + 40)/(1 + 2) = 16 s. La valeur n'est pas une moyenne simple des deux
points affichés (8 et 20 s).

Le fichier Store interne de HA conserve les groupes terminés ; il est
spécifique à l'adresse du contrôleur. Les états intermédiaires et le
dernier relevé ne sont pas persistés. En cas de redémarrage, la première
lecture établit une nouvelle référence ; une observation peut donc être
perdue. Les attributs `cycles_dans_groupe`, `cycles_observes_7j`,
`intervalle_observe_s` et `date_detection` facilitent l'interprétation.

Le temps de fonctionnement n'est pas nécessairement un temps de vidange
à volume constant : arrivée d'eau, marche manuelle, seuils, encrassement,
clapet et conduite influencent le résultat. Une hausse persistante de durée
est un indicateur d'investigation, pas une preuve de pompe usée.

## 6. Dashboard et compteurs horaires

Les exemples de fichiers YAML sont dans [examples/](examples/).
Ils ne sont pas chargés automatiquement par l'intégration.

### Vue compacte (recommandée)

Le fichier [relevage_bubble_apexcharts.yaml](examples/dashboard/relevage_bubble_apexcharts.yaml)
est l'exemple le plus récent, dérivé du dashboard testé dans HA. Il utilise
Bubble Card 3.4.3 et ApexCharts Card 3.2.0, installés séparément :

- deux cartes de synthèse : niveau et état LC231 (alarme/avertissement),
  avec statut hors ligne explicite ;
- deux cartes pompe : démarrages de l'heure courante, dernière durée et
  moyenne 7 jours ;
- niveau et démarrages sur 6 h (bleu = niveau, vert = P1, orange = P2) ;
- histogrammes horaires 24 h et journaliers 14 j côte à côte ;
- tendance de fonctionnement sur 30 jours.

Créer les deux aides **Utility Meter** (compteurs horaires) dans l'UI,
avec les compteurs cumulés P1/P2 pour sources ; ou fusionner
[utility_meter.yaml](examples/utility_meter.yaml) sous la clé existante
`utility_meter:` du fichier de configuration HA. Ne pas doubler les aides.
Elles repartent de zéro à chaque heure pleine, et la première période est
partielle. Le modèle attend
`sensor.grundfos_lc231_relevage_p1_heure` et
`sensor.grundfos_lc231_relevage_p2_heure` ; adapter les IDs à ceux effectivement
créés dans votre installation.

Ajouter une carte manuelle dans une vue, coller l'intégralité du YAML.
Pour une vue plus simple, les exemples
[natif](examples/dashboard/relevage_natif.yaml) et
[ApexCharts sans Bubble](examples/dashboard/relevage_apexcharts.yaml)
n'exigent pas les deux aides horaires.

L'historique commence à l'installation de la supervision ; les compteurs
anciens ne suffisent pas à reconstruire les démarrages antérieurs. Les
groupes individuels ne sont pas agrégés en statistiques long terme ;
ils sont donc limités par la rétention du Recorder. La moyenne 7 jours,
en revanche, est un capteur numérique avec statistiques HA. Selon le
délai de relève, les cycles proches peuvent être groupés ; on ne connaît
pas l'heure de départ à la seconde près.

Documentation : [Bubble Card](https://github.com/Clooos/Bubble-Card),
[ApexCharts Card](https://github.com/RomRider/apexcharts-card),
[Utility Meter](https://www.home-assistant.io/integrations/utility_meter/).

## 7. Notifications

Les deux exemples sont des automatisations HA autonomes à coller dans
l'éditeur YAML. Remplacer `notify.mobile_app_mon_iphone` par l'action
réelle du téléphone :

- [Alarme LC231](examples/automations/alarme_ios.yaml) :
  notification critique iOS lors du passage du capteur binaire à `on`,
  y compris après un rétablissement de disponibilité.
- [Surveillance connexion](examples/automations/surveillance_connexion.yaml) :
  notification classique après 5 minutes consécutives d'indisponibilité,
  puis au retour d'une mesure numérique si l'interruption a duré au moins
  5 minutes. Les temporisations `for` d'une automatisation HA ne sont
  pas persistantes lors d'un redémarrage/rechargement.

Pour une alerte critique, les autorisations iOS sont nécessaires ; tester
une notification clairement identifiée comme test, sans déclencher la pompe
ni simuler une alarme au niveau du contrôleur. La réception réelle d'une
notification critique a été confirmée sur le téléphone lors de la mise en
place initiale.

Référence : [notifications critiques Home Assistant Companion](https://companion.home-assistant.io/docs/notifications/critical-notifications/).

## 8. Diagnostic Bluetooth

- Si le niveau et les alarmes deviennent simultanément indisponibles,
  vérifier le journal de l'intégration `custom_components.grundfos_lc231`.
  Un délai d'attente BLE n'est pas la preuve d'une alarme de pompe.
- Vérifier que Grundfos GO n'occupe pas la connexion et que l'adaptateur
  Bluetooth HA est présent. Sur HA OS, `bluetoothctl list` et
  `bluetoothctl show` peuvent aider selon le contexte de l'add-on SSH.
  Ils ne représentent pas nécessairement tous les proxies HA.
- Le redémarrage de Core/HA a rétabli une interruption observée initialement.
  Des problèmes d'adaptateur HCI peuvent nécessiter un redémarrage de l'hôte ;
  ne pas désactiver le contrôleur de relevage pour dépanner HA.
- Ne pas faire tourner le probe CLI en parallèle de l'intégration ou de GO.
  Désactiver temporairement l'intégration de supervision si nécessaire,
  puis la réactiver après le test ; la régulation locale reste indépendante.
- Si le graphique n'existe pas, vérifier la ressource JavaScript ApexCharts
  et les identifiants des entités ; recharger le navigateur.

## 9. Analyse et tests

Les données originales sont archivées sous [captures/](captures/). Le
fichier du 20 décembre contient 47 observations couvrant notamment 34
références d'objets répondants, dont 10 réponses GENIbus complètes (CRC vérifié).
L'analyse du 19 décembre est conservée à titre historique : ses libellés de
champs non confirmés ne sont pas à réutiliser comme des faits.

À la racine du dépôt, en Python 3.12+ :

```bash
python3 -m unittest discover -s tests -v
python3 tools/inspect_captures.py
python3 tools/inspect_captures.py --ref 93/1
```

Aucune connexion BLE, bibliothèque tierce ou installation HA n'est
nécessaire pour ces tests. Le CI GitHub exécute les tests hors ligne en Python
3.12 et 3.14, sans faire d'essai matériel. La validation en intégration réelle
est distincte ; voir [VALIDATION.md](docs/VALIDATION.md).

Pour un nouveau probe sélectif, utiliser un environnement virtuel et
`grundfos-ble==0.6.0` ; la commande de cette archive attend l'adresse en
premier argument :

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install grundfos-ble==0.6.0
grundfos-ble scan
python tools/lc231_probe.py 'AA:BB:CC:DD:EE:FF' 90/0 90/3 93/1 93/2
```

Remplacer l'adresse fictive. L'outil effectue uniquement des GET et limite
une interrogation à 25 références ; il réutilise le helper CLI privé
`_connected` de la version épinglée. Cette variante autonome a été contrôlée
syntaxiquement et testée sur ses paramètres, mais n'a pas été exécutée
contre le matériel dans ce paquet. Le probe sélectif initial, utilisant le
même helper et les mêmes GET, a été exécuté sur le LC231.
Ne jamais publier une adresse réelle, des tokens, des journaux non expurgés
ou des sauvegardes HA. Le dossier `local-captures/` est ignoré par Git.

## 10. Conservation et licence

Le code du composant est conservé à l'identique du ZIP v0.1.1 installé.
Les documents, captures, outils et exemples ont été ajoutés pour rendre
les résultats reproductibles. Voir [CHANGELOG.md](CHANGELOG.md).

Le dépôt est destiné à une conservation privée initiale. **Aucune licence
de redistribution n'a été choisie pour ce projet** : son propriétaire pourra
en décider avant une éventuelle publication publique. La dépendance
`grundfos-ble` est distribuée sous licence MIT par son auteur ; elle n'est
pas copiée dans ce dépôt. Les marques appartiennent à leurs titulaires.

La documentation et les scripts d'analyse ne garantissent pas la
compatibilité avec les autres versions du LC231 ni d'autres modèles.
