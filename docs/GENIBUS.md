# LC231 GENIbus reverse-engineering notes

## Scope and provenance

The results target the **LC231/2/1-9,0/DOL/EU**, with two pumps and a level
sensor repaired in December 2026. `grundfos-ble==0.6.0` provides the BLE
transport and GENIbus primitives; the Home Assistant component adds
LC231-specific decoding. Experiments used reads only, comparing successive
replies and Grundfos GO Remote readings. Captures are not all simultaneous.

- [December 20 fixtures](../captures/2026-12-20-genibus.json): 47 observations,
  34 distinct responding references, 10 complete frames including repetitions.
- [December 19 initial analysis](../captures/2026-12-19-historical-analysis.json):
  historical hypotheses; earlier daily-counter labels are unconfirmed.
- [Production decoder](../custom_components/grundfos_lc231/decoder.py).
- [Offline verification tool](../tools/inspect_captures.py).

Only originally retained complete frames contain `frame_hex`. Other
observations contain object headers and `data_hex` payloads from the probe.
No missing frame bytes were fabricated.

## 1. Observed frame format

Data class 10 (hex `0a`), objects addressed by a one-byte ID and a two-byte
big-endian sub-ID. For example, `93/1` is an object reference, not the
payload type. The library handles this addressing with `ObjectRef` and GET.

Complete reply for an alarm object with no active alarm:

```text
24 0d f8 e7 0a 09 00 02 3a 01 00 00 02 00 00 dc 50
│  │  │  │  │  │  │  └───┘ │  └──────┘ └───┘ └───┘
│  │  │  │  │  │  │   type  ver size    data   CRC
│  │  │  │  │  │  status
│  │  │  │  │  APDU length
│  │  │  │  class
│  │  logical addresses
│  length
response marker
```

| Frame offset | Size | Observed meaning |
|---:|---:|---|
| 0 | 1 | Reply marker `24` |
| 1 | 1 | Total frame length minus 4 |
| 2–3 | 2 | Logical addresses `f8 e7` |
| 4 | 1 | Class `0a` |
| 5 | 1 | APDU length, excluding CRC |
| 6 | 1 | Status: 0 = success |
| 7–8 | 2 | Object type (uint16 BE) |
| 9 | 1 | Layout version |
| 10–12 | 3 | Payload size (uint24 BE) |
| 13… | variable | Payload |
| end − 2 | 2 | CRC16, big-endian |

The observed frames match this CRC calculation:

```python
import binascii
crc = binascii.crc_hqx(frame[1:-2], 0xffff) ^ 0xffff
assert crc == int.from_bytes(frame[-2:], "big")
```

This describes the captured **single-object replies**, not an exhaustive
protocol specification. Logical addresses are not Bluetooth addresses.
Transmitted GET frames are not retained in the corpus; the upstream library
constructs requests. No independent GENIbus stack or SET commands are used.

Example refusal:

```text
24 05 f8 e7 0a 01 04 ee 26
```

The APDU is reduced to status 4. The controller replied but did not provide
the requested object; that is distinct from a connection timeout or missing
BLE advertisement. Failure to obtain a usable reply from this unit does
not prove the object is absent from every LC231.

## 2. Decoded object layouts

All offsets below are **relative to the payload**, not the frame start.
Floats use big-endian IEEE 754. Versions and sizes are checked before
decoding.

### 2.1 Instantaneous level: 90/3, type 265, version 1 (13 bytes)

```text
3c e6 66 31 00 00 01 00 00 c0 00 00 00
```

| Offset | Format | Interpretation |
|---:|---|---|
| 0 | float32 | Approximately 0.028125 m, or 2.81 cm |
| 4–12 | — | Not interpreted |

GO showed approximately 0.02–0.03 m during the experiments. These observations
and the subsequent variation in live readings led to adopting this field
for v0.1.1. GO readings and captures were not strictly simultaneous; linearity
throughout the full measuring range is not proven. The code rejects NaN,
infinite values and values outside 0–3.5 m (local plausibility check, not a
manufacturer specification). HA exposes centimetres with two decimal places.

### 2.2 Thresholds: 90/0, type 237, version 4 (33 bytes)

```text
00 00 07 00 01 00 01 00 00
3c 23 d7 0a  3e 19 99 9a  3e b3 33 33
3e e6 66 66  3f 00 00 00
00 0a 00 00
```

| Offset | Format | Value |
|---:|---|---:|
| 9 | float32 | 0.01 m |
| 13 | float32 | 0.15 m |
| 17 | float32 | 0.35 m |
| 21 | float32 | 0.45 m |
| 25 | float32 | 0.50 m |

These match the scale displayed in GO. The code exposes them in centimetres
in read order; the precise roles of each threshold and bytes 0–8 and 29–32
are not established. v0.1.1 does not permit threshold changes.

### 2.3 Alarms and warnings: 88/0 and 88/11, type 570, version 1

Observed nominal payload: `00 00`. The probe returned the same complete
reply for both references. A historical alarm reply contained
`00 01 00 a5 00 00`. Words 1 and 165 must **not** be reported as two
confirmed fault codes; the internal structure remains unknown.

The decoder parses an even number of bytes as big-endian uint16 words,
requires a zero terminator and exposes nonzero words. Binary sensors are
active when the respective list is nonempty. This is a conservative
interpretation, not an official alarm catalogue. The LC231's own alarm
system remains the primary protection.

### 2.4 Energy: 87/1, type 232, version 1 (38 bytes)

Complete frame:

```text
24 31 f8 e7 0a 2d 00 00 e8 01 00 00 26
41 b4 c9 99 b1 e0 00 00 00 00 00 00 00 02 00 00 00 00
41 a1 d1 bb 0f c0 00 00 00 00 00 00
41 a7 c1 78 54 00 00 00
13 ec
```

| Offset | Format | Meaning | Approx. value |
|---:|---|---|---:|
| 0 | float64 | Total energy in joules | 96.88 kWh |
| 18 | float64 | Pump 1 energy in joules | 41.52 kWh |
| 30 | float64 | Pump 2 energy in joules | 55.35 kWh |

Conversion: joules / 3,600,000 = kWh. Total energy equals the sum of both
pumps and GO displayed 42 kWh for pump 1 (rounded). Intermediate fields
are not decoded.

### 2.5 Pump statistics: 93/1 and 93/2, type 248, version 2 (28 bytes)

Layout: `struct.unpack(">IHHIIIII", payload)`. Both pumps return the same
layout. Final example for pump 1:

```text
00 00 82 7a | 00 00 | 00 02 | 00 09 a8 ee | 00 00 00 1c | 00 00 00 08 | 00 00 00 f8 | 06 fd c0 55
```

| Offset | Format | Example P1 | Interpretation / confidence |
|---:|---|---:|---|
| 0 | uint32 | 33,402 | Total starts, confirmed against GO and delta |
| 4 | uint16 | 0 | Candidate last-hour counter; one matching observation, diagnostic only |
| 6 | uint16 | 2 | Raw counter, matches neither today nor yesterday in the GO screenshot |
| 8 | uint32 | 633,070 | Cumulative operating time in seconds, confirmed against GO and delta |
| 12 | uint32 | 28 | Presumed raw duration in seconds; one match with yesterday, semantics unknown |
| 16 | uint32 | 8 | Last run duration in seconds, confirmed against GO and delta |
| 20 | uint32 | 248 | Candidate power-up count, unverified, not exposed |
| 24 | uint32 | 117,293,141 | Candidate power-on duration, unverified, not exposed |

Before the final reading, pump 1 reported 33,401 starts, 633,062 s total
operation, and a 20 s last cycle. After: +1 start, +8 s total and 8 s last
cycle. GO displayed 33,402 starts, 175 h 51 min and an 8 s last run. It also
displayed 0 starts today, 4 yesterday, 0 s today, 28 s yesterday and 0 starts
in the last hour. Offset 6 (=2) therefore cannot be used as a daily count
as-is; offset 12 (=28) does not establish its counting period.

Pump 2 reported 12,609 starts, 866,712 s cumulative time (240 h 45 min)
and 0 s last cycle in these captures. Its layout is consistent with P1,
but detailed GO corroboration mainly concerned P1. A zero last duration
does not imply the pump has never run. Computed lifetime averages are
about 19.0 s for P1 and 68.7 s for P2; these combine all historical
conditions and do not diagnose wear.

GO also displays current/last motor current and power factor (cos phi).
These fields have not yet been identified. Dashboard hourly and daily
statistics are therefore derived from total counters instead of speculative
field semantics.

### 2.6 Earlier complete 93/1 frame

```text
24 27 f8 e7 0a 23 00 00 f8 02 00 00 1c
00 00 82 79 00 01 00 01 00 09 a8 e6
00 00 00 14 00 00 00 14 00 00 00 f8 06 fc e4 da
55 b4
```

Type 248, version 2, size 28. The JSON fixtures also include intermediate
and final readings as payloads. This earlier complete frame is not the final
reading.

## 3. Other responding objects

Discovery used ranges of identifiers followed by targeted reads. An object
may contain settings, status, statistics or an unknown structure; do not
write to it for experimentation.

- `87/7` contains floats 0.8, 1900, 5300, 32, 9 and 1 following an initial
  byte. Its payload was identical before and after a manual drain to zero;
  it was ruled out as the dynamic level field.
- `86/8` changed its first byte from `66` to `08` in observations
  associated with a change in operation. Bits are not decoded; this is
  not a verified running/stopped state.
- `87/9` also varies; bit meanings are unknown.
- `87/69` contains `ff c0 00 00` patterns, which are NaN if interpreted
  as float32. Do not treat them as zero measurements.
- `93/0` has a layout distinct from the per-pump stats; not decoded.
- `93/300`, `90/8`, `86/600`, `86/601` and `86/350` returned status 4
  to the library probe.
- Ranges 93/0–20 and 93/280–304 contained 18 and 25 unsupported references,
  respectively; ranges 87/0–20 and 87/67–69 contained 14 in total. These
  counts are not individual captured status replies for every reference.

## 4. Inventory of responding objects

Types are decimal. Sizes are observed byte sizes; alarms may vary in size.
A listed use means the v0.1.1 decoder reads at least one field.

| Reference | Type | Version | Observed size | v0.1.1 usage |
|---|---:|---:|---:|---|
| 86/0 | 228 | 1 | 6 | Unused |
| 86/1 | 227 | 1 | 4 | Unused |
| 86/2 | 229 | 2 | 7 | Unused |
| 86/3 | 258 | 1 | 2 | Unused |
| 86/4 | 268 | 1 | 10 | Unused |
| 86/7 | 303 | 1 | 7 | Unused |
| 86/8 | 303 | 1 | 7 | Unused |
| 87/1 | 232 | 1 | 38 | Energy |
| 87/4 | 251 | 1 | 11 | Unused |
| 87/5 | 230 | 1 | 3 | Unused |
| 87/6 | 231 | 1 | 4 | Unused |
| 87/7 | 275 | 1 | 25 | Unused |
| 87/8 | 601 | 1 | 5 | Unused |
| 87/9 | 602 | 1 | 6 | Unused |
| 87/67 | 252 | 1 | 5 | Unused |
| 87/68 | 254 | 1 | 5 | Unused |
| 87/69 | 256 | 2 | 41 | Unused |
| 88/0 | 570 | 1 | 2 | Alarm |
| 88/11 | 570 | 1 | 2 | Warning |
| 90/0 | 237 | 4 | 33 | Thresholds |
| 90/3 | 265 | 1 | 13 | Level |
| 91/1 | 259 | 1 | 3 | Unused |
| 91/2 | 380 | 1 | 9 | Unused |
| 92/0 | 246 | 1 | 42 | Unused |
| 92/1 | 284 | 1 | 2 | Unused |
| 92/2 | 284 | 1 | 2 | Unused |
| 92/3 | 284 | 1 | 2 | Unused |
| 93/0 | 247 | 1 | 12 | Unused |
| 93/1 | 248 | 2 | 28 | Statistics P1 |
| 93/2 | 248 | 2 | 28 | Statistics P2 |
| 94/0 | 264 | 1 | 2 | Unused |
| 94/1 | 267 | 1 | 2 | Unused |
| 94/2 | 269 | 1 | 3 | Unused |
| 94/3 | 269 | 1 | 7 | Unused |

## 5. Reproduce and extend the findings

Use the [selective probe](../README.md#9-analysis-and-tests) and separate
observations by stable operating condition. Record the timestamp, GO level,
pump, before/after counters and payloads. Avoid connecting GO concurrently
with the probe or HA. Preserve sanitized observations without actual BLE
addresses. Add new payloads as fixtures, check them offline, and only rename
candidate fields after multiple consistent observations. Keep local
regulation operating normally; never deliberately provoke an overflow
to test monitoring.
