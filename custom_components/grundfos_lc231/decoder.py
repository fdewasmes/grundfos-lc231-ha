"""Experimental LC231 layouts, based only on the captured read-only replies."""
import math
import struct
from dataclasses import dataclass

# Object ID, sub-ID, expected type and version, fixed size when known.
OBJECTS = {
    "level": (90, 3, 265, 1, 13),
    "thresholds": (90, 0, 237, 4, 33),
    "alarms": (88, 0, 570, 1, None),
    "warnings": (88, 11, 570, 1, None),
    "energy": (87, 1, 232, 1, 38),
    "p1": (93, 1, 248, 2, 28),
    "p2": (93, 2, 248, 2, 28),
}


@dataclass(frozen=True)
class PumpStats:
    starts: int
    starts_1h: int
    starts_day_candidate: int
    runtime_s: int
    runtime_day_candidate_s: int
    last_cycle_s: int
    power_ups: int
    power_on_s: int


# Keep the layout interpretation explicit; the semantics must be checked in GO Remote.
def pump_stats(payload: bytes) -> PumpStats:
    if len(payload) != 28:
        raise ValueError("Unexpected pump statistics payload size")
    return PumpStats(*struct.unpack(">IHHIIIII", payload))


def fault_words(payload: bytes) -> list[int]:
    if len(payload) < 2 or len(payload) % 2:
        raise ValueError("Invalid fault payload size")
    words = struct.unpack(">" + "H" * (len(payload) // 2), payload)
    if words[-1] != 0:
        raise ValueError("Invalid fault payload terminator")
    return [word for word in words if word != 0]


def decode(payloads: dict[str, bytes]) -> dict:
    for key, spec in OBJECTS.items():
        size = spec[-1]
        if size is not None and len(payloads[key]) != size:
            raise ValueError(f"Unexpected {key} payload size")
    level = struct.unpack_from(">f", payloads["level"])[0]
    if not math.isfinite(level) or not 0 <= level <= 3.5:
        raise ValueError("Invalid level measurement")
    thresholds = struct.unpack_from(">5f", payloads["thresholds"], 9)
    if any(not math.isfinite(v) or not 0 <= v <= 3.5 for v in thresholds):
        raise ValueError("Invalid thresholds")
    energy = struct.unpack_from(">d", payloads["energy"])[0] / 3_600_000
    if not math.isfinite(energy) or energy < 0:
        raise ValueError("Invalid energy measurement")
    result = {
        "niveau": round(level * 100, 2),
        "seuils_cm": [round(x * 100, 2) for x in thresholds],
        "energie": round(energy, 6),
        "mots_alarme": fault_words(payloads["alarms"]),
        "mots_avertissement": fault_words(payloads["warnings"]),
    }
    for p, energy_offset in (("p1", 18), ("p2", 30)):
        pump_energy = struct.unpack_from(">d", payloads["energy"], energy_offset)[0] / 3_600_000
        stats = pump_stats(payloads[p])
        result.update({
            f"{p}_energie": round(pump_energy, 6) if math.isfinite(pump_energy) and pump_energy >= 0 else None,
            f"{p}_demarrages_total": stats.starts,
            f"{p}_demarrages_1h": stats.starts_1h,
            f"{p}_compteur_brut_6": stats.starts_day_candidate,
            f"{p}_duree_totale": round(stats.runtime_s / 3600, 6),
            f"{p}_dernier_cycle": stats.last_cycle_s,
            f"{p}_duree_moyenne": round(stats.runtime_s / stats.starts, 1)
            if stats.starts else None,
            f"{p}_duree_brute_12": stats.runtime_day_candidate_s,
            f"_{p}_runtime_s": stats.runtime_s,
        })
    return result


def detect_cycles(current: dict, previous: dict | None) -> dict:
    """Count starts over the whole observation gap, not necessarily at poll time."""
    values = {}
    for p in ("p1", "p2"):
        key = f"{p}_demarrages_total"
        delta = current[key] - previous[key] if previous is not None else None
        values[f"{p}_demarrages_intervalle"] = delta if delta is not None and delta >= 0 else None
    return values
