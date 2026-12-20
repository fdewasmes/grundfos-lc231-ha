"""Conservative cycle-group estimation and weighted seven-day mean.

An observed group is finalized only after a stable follow-up poll.
No claim of exact start/stop timestamp is made.
"""
from __future__ import annotations

import math

WINDOW_S = 7 * 86400
PUMPS = ("p1", "p2")


class CycleTracker:
    def __init__(self) -> None:
        self.history = {p: [] for p in PUMPS}
        self.pending = {p: [0, 0] for p in PUMPS}  # starts, cumulative runtime seconds
        self.pending_since = {p: None for p in PUMPS}

    def load(self, raw) -> None:
        if not isinstance(raw, dict):
            return
        for p in PUMPS:
            loaded = []
            for item in raw.get(p, []):
                if not isinstance(item, dict):
                    continue
                try:
                    ts, count, duration = float(item["ts"]), int(item["count"]), int(item["duration"])
                except (KeyError, ValueError, TypeError, OverflowError):
                    continue
                if math.isfinite(ts) and count > 0 and duration > 0:
                    loaded.append({"ts": ts, "count": count, "duration": duration})
            self.history[p] = loaded

    def _clear(self, p: str) -> None:
        self.pending[p] = [0, 0]
        self.pending_since[p] = None

    def _prune(self, now: float) -> None:
        for p in PUMPS:
            self.history[p] = [row for row in self.history[p] if now - WINDOW_S <= row["ts"] <= now]

    def observe(self, current: dict, previous: dict | None, now: float,
                gap: float | None, max_gap: float) -> tuple[dict, bool]:
        self._prune(now)
        result = {}
        changed = False
        for p in PUMPS:
            group = None
            if self.pending_since[p] is not None and now - self.pending_since[p] > max(900, 2 * max_gap):
                self._clear(p)
            if previous is None or gap is None or gap > max_gap:
                self._clear(p)
            else:
                ds = current[f"{p}_demarrages_total"] - previous[f"{p}_demarrages_total"]
                dr = current[f"_{p}_runtime_s"] - previous[f"_{p}_runtime_s"]
                if ds < 0 or dr < 0:
                    self._clear(p)
                elif ds > 0 or dr > 0:
                    if ds > 0 or self.pending[p][0] > 0:
                        if self.pending_since[p] is None:
                            self.pending_since[p] = now
                        self.pending[p][0] += ds
                        self.pending[p][1] += dr
                else:
                    # Wait for one stable poll after a group with starts and runtime.
                    count, duration = self.pending[p]
                    if count > 0 and duration > 0:
                        # For an isolated cycle, cross-check the LC231 last-cycle duration.
                        # Reject mismatches instead of contaminating maintenance statistics.
                        last = current[f"{p}_dernier_cycle"]
                        if count > 1 or (last > 0 and abs(last - duration) <= 1):
                            group = {"ts": now, "count": count, "duration": duration}
                            self.history[p].append(group)
                            changed = True
                        self._clear(p)

            result[f"{p}_duree_cycle_observe"] = round(group["duration"] / group["count"], 2) if group else None
            result[f"{p}_cycles_observes"] = group["count"] if group else None
            count = sum(row["count"] for row in self.history[p])
            duration = sum(row["duration"] for row in self.history[p])
            result[f"{p}_duree_moyenne_7j"] = round(duration / count, 2) if count else None
            result[f"{p}_cycles_7j"] = count
        return result, changed
