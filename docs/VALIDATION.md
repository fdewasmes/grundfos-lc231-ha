# Validation et limites de la v0.1.1

Ce document distingue ce qui a été observé sur le LC231 en décembre 2026, ce que couvrent les tests hors ligne, et ce qui reste à vérifier. Il n'est pas une certification du système de relevage.

## État des vérifications

| Fonction | État | Éléments disponibles |
|---|---|---|
| Lecture GENIbus | Observée sur matériel | Lectures GET successives ; 34 objets répondants |
| Format des trames | Vérifié hors ligne | Longueurs, CRC, statuts, types, versions, tailles |
| Niveau | Adopté pour cette installation | Flottant 90/3 ; valeurs proches de GO, affichage HA et évolution visible |
| Seuils | Valeurs confirmées dans GO | 0,01 / 0,15 / 0,35 / 0,45 / 0,50 m |
| Total démarrages P1 | Confirmé | 33 401 → 33 402 ; GO 33 402 |
| Durée cumulée et dernier cycle P1 | Confirmés | +8 s ; dernier cycle 8 s ; comparaison GO |
| Statistiques P2 | Layout identique, à corroborer | Valeurs cohérentes, mais pas de comparaison détaillée simultanée dans GO |
| Énergie | Cohérente | Somme des deux pompes = total ; P1 arrondie dans GO |
| Alarme et avertissement | État nominal constaté | 00 00 ; ancienne alarme non nulle ; codes détaillés non établis |
| Notification iOS | Test de notification réalisé lors de la configuration | Ne pas confondre réception d'une notification avec un essai d'alarme hydraulique réelle |
| Compteurs horaires/journaliers HA | Initialisés | Historique à accumuler ; aucun rétrocalcul d'heures avant installation |
| Graphiques Bubble / ApexCharts | Affichage constaté | Version compacte retenue ; besoin de données enregistrées |
| Suivi de durée de vidange | Algorithme testé hors ligne | Tendance réelle à confirmer après des cycles naturels |
| Alerte perte/reprise BLE | Exemple proposé | L'activation et la réception de cette automatisation ne sont pas vérifiées dans cette archive |

## Tests reproductibles

Depuis la racine du dépôt :

```sh
python3 -m unittest discover -s tests -v
python3 tools/inspect_captures.py
```

15 tests unitaires hors ligne au moment de la constitution de cette archive. Ils couvrent le décodage, les écarts de compteurs, la consolidation des cycles, certaines anomalies et le corpus de captures. Le script de vérification contrôle les 47 observations ; les 10 trames complètes présentes ont un CRC et des longueurs valides. Une CI GitHub Actions est fournie pour exécuter ces contrôles.

Ces tests ne nécessitent ni appareil Bluetooth, ni installation de Home Assistant, ni accès réseau. Ils ne constituent pas un test de bout en bout de l'intégration sur toutes les versions de Home Assistant ou du firmware LC231. Le nouveau probe autonome reprend le mécanisme de GET utilisé sur matériel, mais cette variante n'a pas fait l'objet d'un essai BLE supplémentaire.

## À vérifier après une période normale de fonctionnement

1. Comparer les compteurs cumulés, la dernière durée et le niveau dans HA et GO à des instants proches, en déconnectant GO après la comparaison.
2. Contrôler que chaque démarrage automatique entraîne un incrément sur la bonne pompe. Comparer les compteurs horaires/journaliers HA au nombre d'incréments observés, sans leur attribuer une précision temporelle supérieure au polling.
3. Vérifier que les deux pompes produisent des échantillons de durée valides et que la moyenne récente à sept jours évolue.
4. Comparer les durées des cycles dans des conditions ordinaires comparables : niveau de départ/arrêt, débit entrant et fonctionnement éventuel des deux pompes. Une durée anormalement longue peut provenir d'une obstruction, d'un débit entrant plus fort, d'un changement de seuil, d'une mesure erronée ou d'un problème de pompe. Ne pas conclure automatiquement à son remplacement.
5. Contrôler la disponibilité Bluetooth sur plusieurs jours. Vérifier que les entités deviennent indisponibles en cas de panne du lien, et qu'elles reviennent après reprise. Une coupure ne signifie pas une panne du LC231.
6. Tester la réception de la notification iOS avec une action de test, sans déclencher un débordement ou neutraliser la régulation locale. Vérifier séparément les notifications de perte de télémétrie si l'exemple a été installé.

## Limites de conception assumées

- La v0.1.1 est **en lecture seule** et ne supervise pas le moteur en temps réel. Un cycle de huit secondes peut être invisible entre deux lectures BLE ; son incrément et sa durée peuvent être détectés a posteriori.
- Les sept objets sont lus séquentiellement, pas dans un instantané atomique. Le tracker consolide les changements après stabilisation et ne doit pas interpréter un groupe incohérent comme un cycle individuel.
- Les groupes acceptés sont archivés dans le stockage HA, mais les événements antérieurs à l'installation et les cycles qui ne satisfont pas les règles d'acceptation ne sont pas intégrés à la tendance de sept jours. La courbe peut rester inconnue avant le premier groupe validé.
- Une perte de l'adaptateur HCI a été constatée au cours des essais. Un redémarrage a permis la reprise ; la cause matérielle/logicielle n'est pas résolue par ce composant.
- Le stockage de l'historique relève de Recorder et des compteurs auxiliaires. Les statistiques/graphes ne reconstituent pas l'historique natif du contrôleur avant la mise en service de HA.
- Le LC231 conserve sa propre régulation et ses alarmes ; les notifications HA sont un complément dépendant du BLE, du réseau, de Home Assistant et du téléphone.

Le code embarqué est conservé tel que livré en v0.1.1. Documenter une limite ne signifie pas que cette archive introduit une nouvelle correction.
