# Changelog

## Unreleased — English documentation

- Translate the README, protocol notes, validation report, capture metadata,
  dashboard and notification examples into English.
- Add an MIT license.
- Keep the deployed v0.1.1 integration, entity IDs, unique IDs, attribute
  keys, raw payloads and tests unchanged.

## 0.1.1 — 2026-12-20

- Total and per-pump cumulative energy.
- Confirmed P1 cumulative start counter, cumulative operating time and
  last run duration by comparison with Grundfos GO.
- Unconfirmed raw hourly/daily fields removed from the main presentation,
  retained as disabled-by-default diagnostics.
- Installation and successful reads on HA OS 18.4 / Core 2026.12.2;
  observed BLE interruption and recovery after restarting HA.
- Repository archive: component unchanged from the v0.1.1 ZIP; added
  documentation, captures, offline tools, dashboard and notification examples.

## 0.1.0 — 2026-12-20

- First native Home Assistant integration: GENIbus GETs only, BLE address
  configuration, level, thresholds, alarms, counters, cycle-duration
  estimates and weighted seven-day average.
- Initial native and ApexCharts dashboards.
