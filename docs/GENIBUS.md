# Notes de rétro-ingénierie GENIbus sur LC231

## Périmètre et provenance

Les résultats concernent le contrôleur **LC231/2/1-9,0/DOL/EU**, équipé de deux pompes et d'une sonde de niveau réparée en décembre 2026. La bibliothèque `grundfos-ble==0.6.0` fournit le transport BLE et les primitives GENIbus ; le composant Home Assistant ajoute le décodage spécifique au LC231. Les essais ont été effectués par lecture uniquement, en comparant plusieurs réponses entre elles et avec Grundfos GO Remote. Les captures n'ont pas toutes été effectuées au même instant.

- [Fixtures du 20 décembre](../captures/2026-12-20-genibus.json) : 47 observations, 34 références distinctes ayant répondu, dont 10 trames intégrales (répétitions comprises).
- [Analyse initiale du 19 décembre](../captures/2026-12-19-historical-analysis.json) : hypothèses historiques ; les anciens intitulés de compteurs journaliers sont à considérer comme non validés.
- [Décodeur utilisé en production](../custom_components/grundfos_lc231/decoder.py).
- [Vérificateur hors ligne](../tools/inspect_captures.py).

Seules les trames effectivement conservées portent un champ `frame_hex`. Les autres observations ont uniquement un en-tête d'objet et son `data_hex`, issus du probe. Aucun octet d'une trame manquante n'a été inventé pour compléter une capture.

## 1. Format observé

Classe de données 10 (hexadécimal `0a`), objets adressés par un ID sur un octet et un sous-ID sur deux octets, en ordre réseau (big-endian). Exemple : `93/1` est une référence d'objet, pas le type de son contenu. Ce mécanisme d'adressage est géré par `ObjectRef` et le GET de la bibliothèque.

Une réponse complète, ici l'objet alarmes sans alarme :

```text
24 0d f8 e7 0a 09 00 02 3a 01 00 00 02 00 00 dc 50
│  │  │  │  │  │  │  └───┘ │  └──────┘ └───┘ └───┘
│  │  │  │  │  │  │   type  ver taille  données CRC
│  │  │  │  │  │  statut
│  │  │  │  │  longueur APDU
│  │  │  │  classe
│  │  adresses logiques
│  longueur
marqueur de réponse
```

| Offset de trame | Taille | Signification observée |
|---:|---:|---|
| 0 | 1 | marqueur de réponse `24` |
| 1 | 1 | longueur : taille totale de la trame moins 4 |
| 2–3 | 2 | adresses logiques `f8 e7` |
| 4 | 1 | classe `0a` |
| 5 | 1 | longueur de l'APDU, hors CRC |
| 6 | 1 | statut : 0 = réponse OK |
| 7–8 | 2 | type d'objet (uint16 BE) |
| 9 | 1 | version du layout |
| 10–12 | 3 | taille du payload (uint24 BE) |
| 13… | variable | payload |
| fin − 2 | 2 | CRC16, big-endian |

Sur ces captures, le calcul du CRC correspond à :

```python
import binascii
crc = binascii.crc_hqx(frame[1:-2], 0xffff) ^ 0xffff
assert crc == int.from_bytes(frame[-2:], "big")
```

Il s'agit du format des réponses **à un seul objet** observées, non d'une spécification exhaustive du protocole. Les adresses logiques ne sont pas des adresses Bluetooth. Les trames GET émises ne figurent pas dans les captures conservées ; la bibliothèque construit les requêtes. On n'implémente pas une pile GENIbus indépendante et on n'utilise aucun SET.

Exemple de refus :

```text
24 05 f8 e7 0a 01 04 ee 26
```

APDU réduite au statut 4. Le contrôleur a répondu mais n'a pas fourni l'objet demandé ; cela ne signifie pas que le Bluetooth est hors service. Un timeout de connexion ou une absence de publicité sont des échecs distincts. L'absence de réponse exploitable sur notre appareil ne prouve pas l'absence de l'objet sur tout LC231.

## 2. Layouts exploités

Tous les offsets ci-dessous sont **relatifs au payload**, pas au début de la trame. Les flottants sont IEEE 754 en big-endian. Les versions et tailles sont contrôlées avant le décodage.

### 2.1 Niveau instantané : 90/3, type 265, version 1 (13 octets)

```text
3c e6 66 31 00 00 01 00 00 c0 00 00 00
```

| Offset | Format | Interprétation |
|---:|---|---|
| 0 | float32 | 0,028125 m environ, soit 2,81 cm |
| 4–12 | — | non interprété |

La comparaison avec GO (environ 0,02–0,03 m pendant les essais) et l'évolution en service ont permis d'adopter ce champ pour la v0.1.1. La mesure GO et la capture ne sont pas strictement simultanées ; la linéarité sur toute la plage n'est pas démontrée. Le code rejette NaN, infinis et valeurs hors de 0 à 3,5 m (contrôle de plausibilité local, pas une spécification constructeur). Home Assistant expose le niveau en centimètres avec deux décimales dans la valeur du capteur.

### 2.2 Seuils : 90/0, type 237, version 4 (33 octets)

```text
00 00 07 00 01 00 01 00 00
3c 23 d7 0a  3e 19 99 9a  3e b3 33 33
3e e6 66 66  3f 00 00 00
00 0a 00 00
```

| Offset | Format | Valeur |
|---:|---|---:|
| 9 | float32 | 0,01 m |
| 13 | float32 | 0,15 m |
| 17 | float32 | 0,35 m |
| 21 | float32 | 0,45 m |
| 25 | float32 | 0,50 m |

Les valeurs concordent avec les graduations visibles dans GO. Le code les expose en cm, dans l'ordre lu ; les fonctions précises de chaque seuil, les octets 0–8 et 29–32 ne sont pas établis. La v0.1.1 ne permet pas de modifier ces seuils.

### 2.3 Alarmes et avertissements : 88/0 et 88/11, type 570, version 1

Payload observé dans l'état nominal : `00 00`. Le probe a renvoyé la même trame complète pour les deux références. Lors d'un relevé historique, `00 01 00 a5 00 00` avait été observé pour une alarme : les mots 1 et 165 ne doivent **pas** être présentés comme deux codes d'erreur certains (la structure interne n'est pas connue).

Le décodeur traite un nombre pair d'octets en mots uint16 BE, exige un dernier mot nul et expose les mots non nuls. Les binary sensors sont actifs si la liste correspondante est non vide. Cette règle est une interprétation prudente, pas un catalogue officiel d'alarmes. Le capteur d'alarme local du LC231 reste la protection principale.

### 2.4 Énergie : 87/1, type 232, version 1 (38 octets)

Trame intégrale :

```text
24 31 f8 e7 0a 2d 00 00 e8 01 00 00 26
41 b4 c9 99 b1 e0 00 00 00 00 00 00 00 02 00 00 00 00
41 a1 d1 bb 0f c0 00 00 00 00 00 00
41 a7 c1 78 54 00 00 00
13 ec
```

| Offset | Format | Signification | Valeur approx. |
|---:|---|---|---:|
| 0 | float64 | énergie totale en joules | 96,88 kWh |
| 18 | float64 | énergie pompe 1 en joules | 41,52 kWh |
| 30 | float64 | énergie pompe 2 en joules | 55,35 kWh |

Conversion : joules / 3 600 000 = kWh. L'énergie totale correspond à la somme des deux pompes, et GO affichait 42 kWh pour la pompe 1 (arrondi). Les champs intermédiaires ne sont pas décodés.

### 2.5 Statistiques de pompe : 93/1 et 93/2, type 248, version 2 (28 octets)

La structure est `struct.unpack(">IHHIIIII", payload)`. Les deux pompes renvoient le même layout. Exemple final de la pompe 1 :

```text
00 00 82 7a | 00 00 | 00 02 | 00 09 a8 ee | 00 00 00 1c | 00 00 00 08 | 00 00 00 f8 | 06 fd c0 55
```

| Offset | Format | Exemple P1 | Interprétation / niveau de confiance |
|---:|---|---:|---|
| 0 | uint32 | 33 402 | nombre total de démarrages, confirmé GO et delta |
| 4 | uint16 | 0 | candidat compteur dernière heure ; concordance ponctuelle, diagnostic uniquement |
| 6 | uint16 | 2 | compteur brut ; ne concorde ni avec aujourd'hui ni hier sur la capture GO |
| 8 | uint32 | 633 070 | temps cumulé de fonctionnement, secondes, confirmé GO et delta |
| 12 | uint32 | 28 | durée brute en secondes présumées, concordance ponctuelle avec hier mais sémantique inconnue |
| 16 | uint32 | 8 | durée du dernier fonctionnement, secondes, confirmée GO et delta |
| 20 | uint32 | 248 | candidat nombre de mises sous tension, non validé, non exposé |
| 24 | uint32 | 117 293 141 | candidat durée sous tension, non validé, non exposé |

Avant le dernier relevé, la pompe 1 affichait 33 401 démarrages, 633 062 s au total, 20 s au dernier cycle. Après : +1 démarrage, +8 s cumulées et dernier cycle de 8 s. GO affichait 33 402 démarrages, 175 h 51 min et dernier cycle 8 s. GO affichait aussi 0 démarrage aujourd'hui, 4 hier, 0 s aujourd'hui, 28 s hier et 0 la dernière heure. Ainsi, l'offset 6 (=2) ne peut pas être utilisé comme compteur journalier tel quel ; l'offset 12 (=28) ne suffit pas à démontrer sa période de comptage.

Pompe 2 : 12 609 démarrages, 866 712 s cumulées (240 h 45 min), dernier cycle 0 s dans les captures. La similitude de structure est cohérente ; la comparaison GO détaillée concernait surtout P1. Une valeur de dernier cycle zéro n'implique pas que la pompe n'a jamais tourné. La moyenne historique calculée vaut environ 19,0 s pour P1 et 68,7 s pour P2 : ces moyennes mélangent toutes les conditions anciennes, et ne sont pas un diagnostic d'usure.

Les statistiques GO de courant (actuel, dernier) et cos phi n'ont pas été identifiées. Les statistiques par heure et jour du dashboard sont donc dérivées des compteurs cumulés et non d'une interprétation hasardeuse de ces champs.

### 2.6 Trame intégrale antérieure de 93/1

```text
24 27 f8 e7 0a 23 00 00 f8 02 00 00 1c
00 00 82 79 00 01 00 01 00 09 a8 e6
00 00 00 14 00 00 00 14 00 00 00 f8 06 fc e4 da
55 b4
```

Type 248, version 2, taille 28. Les captures JSON contiennent également les relevés intermédiaires et finaux sous forme de payload. Cette trame ancienne n'est pas celle du relevé final.

## 3. Objets répondants non exploités

La découverte a été réalisée par plages d'identifiants, puis lectures ciblées. Un objet qui répond n'est pas nécessairement un capteur : il peut correspondre à un paramètre, un état, une statistique ou une structure inconnue. Ne pas écrire dedans pour le tester.

Quelques constats :
- `87/7` contient des flottants 0,8 ; 1900 ; 5300 ; 32 ; 9 ; 1 après un octet initial. Son payload est demeuré identique avant et après une vidange manuelle à zéro. Il n'a pas été retenu comme niveau dynamique.
- `86/8` passe notamment d'un premier octet `66` à `08` lors des relevés associés au changement de fonctionnement. Les bits ne sont pas décodés : il ne constitue pas un état marche/arrêt validé.
- `87/9` varie aussi ; le sens des bits reste inconnu.
- `87/69` comporte des motifs `ff c0 00 00`, correspondant à NaN si lus en float32. Ne pas en déduire une mesure nulle.
- `93/0` présente un layout différent des statistiques P1/P2 ; non interprété.
- Les objets `93/300`, `90/8`, `86/600`, `86/601` et `86/350` ont renvoyé le statut 4 avec le probe de la bibliothèque.
- Les plages 93/0–20 et 93/280–304 ont respectivement 18 et 25 objets non supportés ; les plages 87/0–20 et 87/67–69, 14 au total. Ces comptes ne valent pas une capture individuelle de statut pour chaque référence.

## 4. Inventaire des objets répondants

Les types sont décimaux. Taille en octets, telle qu'observée ; les alarmes ont une taille variable. « Utilisé » signifie que le décodeur de la v0.1.1 exploite au moins un champ de cet objet.

| Référence | Type | Version | Taille observée | Usage v0.1.1 |
|---|---:|---:|---:|---|
| 86/0 | 228 | 1 | 6 | Non exploité |
| 86/1 | 227 | 1 | 4 | Non exploité |
| 86/2 | 229 | 2 | 7 | Non exploité |
| 86/3 | 258 | 1 | 2 | Non exploité |
| 86/4 | 268 | 1 | 10 | Non exploité |
| 86/7 | 303 | 1 | 7 | Non exploité |
| 86/8 | 303 | 1 | 7 | Non exploité |
| 87/1 | 232 | 1 | 38 | Énergie |
| 87/4 | 251 | 1 | 11 | Non exploité |
| 87/5 | 230 | 1 | 3 | Non exploité |
| 87/6 | 231 | 1 | 4 | Non exploité |
| 87/7 | 275 | 1 | 25 | Non exploité |
| 87/8 | 601 | 1 | 5 | Non exploité |
| 87/9 | 602 | 1 | 6 | Non exploité |
| 87/67 | 252 | 1 | 5 | Non exploité |
| 87/68 | 254 | 1 | 5 | Non exploité |
| 87/69 | 256 | 2 | 41 | Non exploité |
| 88/0 | 570 | 1 | 2 | Alarme |
| 88/11 | 570 | 1 | 2 | Avertissement |
| 90/0 | 237 | 4 | 33 | Seuils |
| 90/3 | 265 | 1 | 13 | Niveau |
| 91/1 | 259 | 1 | 3 | Non exploité |
| 91/2 | 380 | 1 | 9 | Non exploité |
| 92/0 | 246 | 1 | 42 | Non exploité |
| 92/1 | 284 | 1 | 2 | Non exploité |
| 92/2 | 284 | 1 | 2 | Non exploité |
| 92/3 | 284 | 1 | 2 | Non exploité |
| 93/0 | 247 | 1 | 12 | Non exploité |
| 93/1 | 248 | 2 | 28 | Statistiques P1 |
| 93/2 | 248 | 2 | 28 | Statistiques P2 |
| 94/0 | 264 | 1 | 2 | Non exploité |
| 94/1 | 267 | 1 | 2 | Non exploité |
| 94/2 | 269 | 1 | 3 | Non exploité |
| 94/3 | 269 | 1 | 7 | Non exploité |

## 5. Reproduire et étendre les résultats

Utiliser [le probe sélectif](../README.md#9-analyse-et-tests), en séparant les relevés par état stable. Enregistrer heure, niveau GO, pompe concernée, compteurs avant/après et payloads. Éviter de connecter GO en même temps que le probe ou Home Assistant. Conserver les données de terrain sans adresse réelle. Ajouter les nouveaux payloads comme fixtures, les vérifier hors ligne et ne renommer un champ candidat qu’après plusieurs observations concordantes. Laisser la régulation locale fonctionner normalement ; ne jamais provoquer une situation de débordement à des fins de test.
