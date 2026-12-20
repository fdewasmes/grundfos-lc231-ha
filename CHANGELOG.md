# Historique

## 0.1.1 — 2026-12-20

- Énergie cumulée totale et par pompe.
- Confirmation du compteur cumulé, du temps cumulé et de la dernière durée P1
  par comparaison avec Grundfos GO.
- Champs horaires/journaliers bruts non confirmés : retirés de la présentation
  principale et conservés comme diagnostics désactivés par défaut.
- Installation et lectures réussies dans HA OS 18.4 / Core 2026.12.2 ;
  interruption BLE observée et rétablissement après redémarrage de HA.
- Distribution GitHub de conservation : code du composant inchangé par rapport
  au ZIP v0.1.1 ; ajout de documentation, captures et outils hors ligne, des
  exemples de dashboard et de notifications.

## 0.1.0 — 2026-12-20

- Première intégration native Home Assistant, GET GENIbus uniquement,
  configuration par adresse BLE, niveau, seuils, alarmes, compteurs, estimation
  de durée des cycles et moyenne pondérée sur 7 jours.
- Premiers tableaux de bord natif et ApexCharts.
