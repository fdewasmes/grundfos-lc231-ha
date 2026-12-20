# Grundfos LC231 for Home Assistant

A local, **read-only** custom Home Assistant integration for monitoring a
Grundfos LC 231 two-pump lifting station over Bluetooth Low Energy (BLE).
No MQTT broker or Grundfos cloud service is required.

**Archived integration version: 0.1.1 — December 20, 2026.** Originally
tested on Home Assistant OS 18.4, Core 2026.12.2, Python 3.14 on a Raspberry
Pi, using an LC231/2/1-9,0/DOL/EU. Initial reads, installation and dashboard
worked. A Bluetooth interruption was also observed; long-term stability
remains to be established.

> Experimental, independent project, not affiliated with Grundfos or Home
> Assistant. This integration does not replace the local controller,
> level sensor, local protections or alarms. It provides no pump control
> actions. HA notifications are supplementary monitoring, not a certified
> safety system.

## 1. Goals

- Display the water level, configured thresholds, alarms and warnings.
- Monitor start counts, cumulative operating time and energy for each pump.
- Track changes in operating time per cycle to identify potential performance
  degradation.
- Calculate hourly and daily starts from cumulative counters.
- Notify a phone of an alarm or prolonged loss of monitoring.

The LC231 measurements are based on empirical analysis of GENIbus replies,
using [grundfos-ble 0.6.0](https://pypi.org/project/grundfos-ble/0.6.0/)
and its [protocol documentation](https://github.com/83noit/grundfos-ble/blob/main/docs/protocol.md).
The upstream library primarily targets other pump families; the LC231
object layouts have been investigated separately here.

See **[GENIbus analysis, frames and offsets](docs/GENIBUS.md)** and
**[validation, limitations and future investigations](docs/VALIDATION.md)**.

## 2. Manual installation

### Prerequisites

- Working Home Assistant Bluetooth with an adapter capable of connecting to
  the BLE device, not merely receiving advertisements.
- Access to the HA configuration directory (e.g. Samba or SSH).
- The LC231 Bluetooth address, entered in the UI, never hard-coded here.
- A normally configured LC231 and functioning level sensor.
- Home Assistant installs the pinned Python dependency `grundfos-ble==0.6.0`
  from the manifest. Do not manually install a different version in Core.

### Procedure

1. Download the repository or release archive. Copy
   `custom_components/grundfos_lc231/` into HA's
   `/config/custom_components/` directory.
2. Disconnect Grundfos GO Remote and stop any external polling or old MQTT
   publisher using the same controller.
3. Restart Home Assistant Core.
4. Open **Settings → Devices & services → Add integration** and search for
   **Grundfos LC231**.
5. Enter the controller's BLE address. Recommended polling interval:
   **60 seconds** (configurable from 30 to 600 seconds in integration options).
6. The first successful update is required for entities to appear. The
   controller address forms part of the unique identity, preventing duplicate
   config entries for the same device.
7. Compare water level, alarms and counters with Grundfos GO, using each
   application in turn.

To update, back up HA, replace only the `custom_components/grundfos_lc231`
directory and restart Core. Entities and history normally survive when their
unique IDs remain unchanged. Do not overwrite unrelated integrations.

This is a manually installed custom integration, not yet listed in HACS.
Automatic discovery of other Grundfos models is not enabled.

## 3. Architecture

```mermaid
flowchart LR
    LC["LC231: autonomous regulation + 2 pumps"]
    BLE["BLE / GENIbus via grundfos-ble"]
    CO["Home Assistant DataUpdateCoordinator"]
    DE["Object decoder"]
    CT["Cycle-group tracker"]
    EN["HA entities and Recorder"]
    DA["Dashboard / notifications"]
    LC -->|"GET replies"| BLE --> CO --> DE --> CT --> EN --> DA
```

| File | Responsibility |
|---|---|
| `manifest.json` | Dependencies, Bluetooth, version, configuration UI |
| `config_flow.py` | BLE address, polling interval and reload options |
| `coordinator.py` | Obtain a connectable device through HA Bluetooth, open a session, read seven objects sequentially, disconnect |
| `decoder.py` | Size validation, big-endian decoding and counters |
| `cycles.py` | Conservative cycle-group estimation and weighted seven-day mean |
| `entity.py` | Identity, device association and coordinated availability |
| `sensor.py` | Numeric sensors, state classes and diagnostic attributes |
| `binary_sensor.py` | Alarm and warning problem indicators |
| `__init__.py` | Config-entry and platform lifecycle |

Each poll opens a session, reads `90/3, 90/0, 88/0, 88/11, 87/1, 93/1, 93/2`
using only `get_object`, then disconnects in a `finally` block. Reads are
spaced by 150 ms. The poll has a 50-second timeout and disconnection a
12-second timeout. Failed reads make HA entities unavailable rather than
fabricating zero values. Actual gaps may exceed the nominal polling interval.

The transport uses the connectable BLE device returned by Home Assistant.
Bluetooth operation has been observed, but precise adapter selection and
automatic roaming between remote proxies have not been verified on this
LC231. See [HA Bluetooth integration development](https://developers.home-assistant.io/docs/core/bluetooth/).

## 4. Entities

The IDs below are the preferred IDs set by the source. HA may rename them
when resolving collisions or when users customize them. **For backwards
compatibility, the original French entity keys and attribute names are
intentionally retained**. This preserves entity registry IDs, dashboards,
automations and Recorder histories. The original deployed component is
unchanged; its built-in sensor labels remain French, and the configuration
flow already supports English and French. The example dashboards have been
translated into English.

All numeric entities use the `sensor` domain. Replace `pN` with `p1` or `p2`.

| ID suffix (after `sensor.grundfos_lc231_`) | Unit | Meaning |
|---|---:|---|
| niveau | cm | Tank level; `seuils_cm` attribute |
| energie | kWh | Total energy |
| pN_energie | kWh | Cumulative energy per pump |
| pN_demarrages_total | — | Cumulative start counter |
| pN_duree_totale | h | Cumulative operating time |
| pN_dernier_cycle | s | Last run duration reported by the LC231 |
| pN_duree_moyenne | s | Lifetime operating time divided by cumulative starts |
| pN_demarrages_intervalle | — | Counter difference between polls |
| pN_duree_cycle_observe | s | Mean run duration for a newly accepted cycle group |
| pN_duree_moyenne_7j | s | Weighted mean of accepted groups in the last seven days |

Binary sensors: `binary_sensor.grundfos_lc231_alarme` and
`binary_sensor.grundfos_lc231_avertissement`. Their `mots_bruts` attribute
contains nonzero words from the reply, not a verified list of fault codes.
They are `on` when the corresponding list is nonempty, `off` otherwise,
and `unavailable` on read failure.

The following **diagnostics are disabled by default** because their exact
semantics are unconfirmed: `pN_demarrages_1h`, `pN_compteur_brut_6`,
`pN_duree_brute_12`. The `decodage_experimental` attribute also identifies
tentative or derived measurements.

Cumulative totals have the `total_increasing` state class. HA Recorder
can provide hourly or daily historical changes. Start times are approximate,
based on BLE poll timestamps. Unknown values remain unknown; no data is not
equivalent to zero.

## 5. Cycle duration calculations

Let S be the cumulative number of starts and T cumulative operating time
in seconds, read directly from 93/1 or 93/2.

- Starts between polls: ΔS = S(n) - S(n-1).
- Additional run time: ΔT = T(n) - T(n-1).
- Lifetime mean: T/S when S > 0.
- For each pump, positive start increments and corresponding run-time changes
  accumulate until a subsequent stable poll; together they form a group.
- For a group with one start, ΔT must agree with the reported last run
  duration within ±1 second, and that reported duration must be positive.
- Multiple starts are not artificially split into individual observations:
  a group yields ΔT / ΔS and contains ΔS cycles.
- Counter resets, decreasing values, stale groups and poll gaps exceeding
  max(3 × configured interval, 300 s) exclude groups from the trend.
  The first poll never invents starts.

The seven-day mean is **weighted by number of cycles**: sum of accepted
group durations divided by sum of accepted group start counts. For example,
one 8-second cycle and a group of two cycles totaling 40 seconds yield
(8 + 40)/(1 + 2) = 16 seconds, not the simple mean of 8 and 20.

HA's internal Store persists completed groups, keyed by controller address.
Pending groups and the previous poll are not persisted. A restart establishes
a new baseline, so a group can be lost. Attributes `cycles_dans_groupe`,
`cycles_observes_7j`, `intervalle_observe_s` and `date_detection` aid
interpretation.

Operating time is not necessarily the time to drain a constant volume.
Inflow, manual operation, thresholds, fouling, check valves and pipework
can influence it. A sustained increase is a reason to investigate, not proof
that a pump needs replacement.

## 6. Dashboard and hourly counters

YAML examples are in [examples/](examples/). The integration does not
automatically install them.

### Compact view (recommended)

[lifting_station_bubble_apexcharts.yaml](examples/dashboard/lifting_station_bubble_apexcharts.yaml)
is the latest example, translated from the dashboard tested in HA. It requires
Bubble Card 3.4.3 and ApexCharts Card 3.2.0, installed separately.

- Two summary cards for water level and LC231 status (alarm/warning), with
  explicit offline indication.
- Two pump cards showing current-hour starts, last run duration and
  seven-day average.
- Water level and starts over six hours (blue = level, green = P1, orange = P2).
- Side-by-side hourly (24 h) and daily (14 d) start histograms.
- Thirty-day run-duration trend.

Create two **Utility Meter** helpers in the HA UI using the cumulative P1/P2
start counters as sources; alternatively merge [utility_meter.yaml](examples/utility_meter.yaml)
into the existing `utility_meter:` key in HA configuration. Do not create
duplicate helpers. They reset at each full hour, and the first period is
partial. The dashboard expects `sensor.grundfos_lc231_relevage_p1_heure`
and `sensor.grundfos_lc231_relevage_p2_heure`; adjust those IDs to match
your actual helpers.

Add a manual card to a view and paste the YAML. The simpler
[native](examples/dashboard/lifting_station_native.yaml) and
[ApexCharts without Bubble](examples/dashboard/lifting_station_apexcharts.yaml)
examples do not require the two hourly helpers.

History begins when monitoring is installed. Cumulative historical counters
cannot reconstruct earlier starts. Individual cycle-group samples are not
aggregated into long-term statistics and therefore depend on Recorder
retention. The seven-day mean is a numerical measurement sensor with HA
statistics. Starts during a poll gap may be grouped; exact start times are
unknown.

References: [Bubble Card](https://github.com/Clooos/Bubble-Card),
[ApexCharts Card](https://github.com/RomRider/apexcharts-card),
[Utility Meter](https://www.home-assistant.io/integrations/utility_meter/).

## 7. Notifications

The two standalone HA automation examples can be pasted into the YAML editor.
Replace `notify.mobile_app_your_iphone` with your phone's actual notification
action.

- [LC231 alarm](examples/automations/alarm_ios.yaml): iOS critical alert
  when the alarm binary sensor changes to `on`, including recovery to an
  active alarm after an unavailable state.
- [Connection monitoring](examples/automations/connection_monitoring.yaml):
  normal notification after five consecutive minutes of unavailability,
  then a recovery notification when a numeric reading returns after at
  least five minutes offline. HA automation `for` timers do not persist
  across restarts/reloads.

Critical alerts require iOS permissions. Test using a clearly marked test
notification, without starting the pump or simulating a controller alarm.
A critical notification was received during initial configuration; the
entire hydraulic alarm path was not tested.

See [HA Companion critical notifications](https://companion.home-assistant.io/docs/notifications/critical-notifications/).

## 8. Bluetooth troubleshooting

- If level and alarm entities become unavailable simultaneously, check
  `custom_components.grundfos_lc231` in the logs. A BLE timeout does not
  establish a pump fault.
- Ensure Grundfos GO is disconnected and the HA Bluetooth adapter is
  present. On HA OS, `bluetoothctl list` and `bluetoothctl show` may help
  depending on the SSH app context; they do not necessarily list remote
  HA proxies.
- Restarting HA restored a previously observed interruption. HCI adapter
  problems may require restarting the host. Do not disable the lifting
  station's local controller to troubleshoot HA.
- Do not run the CLI probe in parallel with HA monitoring or GO. Temporarily
  disable the HA integration if needed and re-enable it after testing;
  local regulation is independent.
- If charts fail to appear, check ApexCharts JavaScript resources and
  entity IDs, then reload the browser.

## 9. Analysis and tests

Original observations are archived in [captures/](captures/). The December
20 fixture contains 47 observations covering 34 distinct responding
objects, including 10 complete GENIbus replies with verified CRCs. The
December 19 analysis is historical; unconfirmed field names are not facts.

From the repository root, with Python 3.12+:

```sh
python3 -m unittest discover -s tests -v
python3 tools/inspect_captures.py
python3 tools/inspect_captures.py --ref 93/1
```

These tests do not require Bluetooth, third-party packages or a running
HA installation. GitHub Actions runs them with Python 3.12 and 3.14.
Real integration testing is separate; see [VALIDATION.md](docs/VALIDATION.md).

To probe additional objects, use a virtual environment and the pinned
`grundfos-ble==0.6.0`. The archived tool takes the BLE address first:

```sh
python3 -m venv .venv
source .venv/bin/activate
pip install grundfos-ble==0.6.0
grundfos-ble scan
python tools/lc231_probe.py 'AA:BB:CC:DD:EE:FF' 90/0 90/3 93/1 93/2
```

Replace the placeholder address. The tool performs GETs only, limits a probe
to 25 references and reuses the pinned private CLI helper `_connected`.
This standalone variant has been syntax-checked and its argument parser
tested, but not separately tested against hardware. The original selective
probe, based on the same helper and GETs, was used on the LC231.

Never publish actual BLE addresses, tokens, unsanitized logs or HA backups.
The `local-captures/` directory is ignored by Git.

## 10. License and preservation

The archived component is unchanged from the deployed v0.1.1 ZIP.
Documentation, captures, offline tools and deployment examples have been
added to make the findings reproducible. See [CHANGELOG.md](CHANGELOG.md).

This project is released under the [MIT License](LICENSE).
The independent upstream dependency `grundfos-ble` is also released under
MIT; its source is not bundled here. Trademarks belong to their respective
owners.

These empirical results do not guarantee compatibility with different
LC231 firmware versions or other Grundfos controllers.
