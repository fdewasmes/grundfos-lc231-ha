# Validation and limitations of v0.1.1

This document distinguishes hardware observations made in December 2026,
offline tests and pending verification. It is not a certification of the
lifting station.

## Verification status

| Function | Status | Evidence |
|---|---|---|
| GENIbus reads | Observed on hardware | GET reads; 34 responding objects |
| Frame format | Offline verification | Lengths, CRCs, status, type, version and sizes |
| Level | Adopted for this installation | 90/3 float; close to GO readings, visible live in HA |
| Thresholds | Values confirmed in GO | 0.01 / 0.15 / 0.35 / 0.45 / 0.50 m |
| P1 total starts | Confirmed | 33,401 → 33,402; GO 33,402 |
| P1 cumulative time and last cycle | Confirmed | +8 s, last cycle 8 s, GO comparison |
| P2 statistics | Same layout, pending corroboration | Consistent readings, no simultaneous detailed GO comparison |
| Energy | Consistent | Sum of pump totals equals overall total; P1 rounded in GO |
| Alarm and warning | Nominal state observed | 00 00; historical nonzero alarm; detailed codes unknown |
| iOS notification | Notification test during setup | Receipt does not prove a real hydraulic alarm was exercised |
| HA hourly/daily counters | Initialized | History must accumulate; no historical reconstruction |
| Bubble / ApexCharts graphs | Display observed | Compact version accepted; requires recorded measurements |
| Drain-duration trend | Algorithm tested offline | Confirm real trends after natural cycles |
| BLE loss/recovery alert | Example provided | Installation and receipt not verified in this archive |

## Reproducible tests

From the repository root:

```sh
python3 -m unittest discover -s tests -v
python3 tools/inspect_captures.py
```

All 15 offline tests passed when the archive was built. They cover object
decoding, counter differences, cycle-group consolidation, certain anomalies
and the capture corpus. The inspection tool verifies 47 observations;
all 10 complete retained frames have valid lengths and CRCs. The included
GitHub Actions workflow runs these offline checks.

No Bluetooth device, HA installation or network connection is required.
These are not end-to-end integration tests across all Home Assistant and
LC231 firmware versions. The standalone probe reuses the mechanism employed
on hardware but has not undergone an additional BLE test.

## Checks after a period of normal operation

1. Compare cumulative counters, last duration and water level in HA and GO
   at similar times, disconnecting GO afterwards.
2. Check that each automatic start increments the correct pump counter.
   Compare HA hourly/daily counts with observed increments; timestamps are
   no more precise than polling.
3. Verify that both pumps produce accepted duration samples and that the
   recent seven-day mean changes.
4. Compare cycle lengths under comparable normal conditions: start/stop levels,
   incoming flow and whether both pumps are operating. A longer cycle could
   indicate a blockage, increased inflow, threshold change, measurement error
   or pump issue. Do not automatically conclude that the pump needs replacement.
5. Check BLE availability over several days. Verify that entities become
   unavailable on loss of the link and recover when it returns. A link outage
   does not establish a controller fault.
6. Verify iOS delivery with a test notification, without deliberately
   overflowing or disabling local regulation. Test the separate telemetry
   loss/recovery notifications if that example is installed.

## Known design limitations

- v0.1.1 is **read-only** and does not provide real-time motor status. An
  eight-second run may fall between polls; its counter increment and
  duration can be detected retrospectively.
- Seven objects are read sequentially rather than atomically. The tracker
  consolidates after a stable poll and avoids treating inconsistent groups
  as individual runs.
- Accepted groups are persisted in HA; historical events before installation
  and runs that fail acceptance checks are not part of the seven-day trend.
  The trend may remain unknown until the first accepted group.
- An HCI adapter loss was observed. Restarting restored operation but the
  underlying hardware/software cause remains unresolved.
- Recorder and helper counters provide history. The integration does not
  recreate the native controller's historical starts before deployment.
- The LC231 maintains its own regulation and alarms. HA alerts are supplementary
  and depend on BLE, network, Home Assistant and the phone.

The embedded source is preserved as delivered in v0.1.1. Documenting a
limitation does not imply that this archive introduces a fix.
