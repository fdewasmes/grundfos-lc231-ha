"""Validate conservative detection on synthetic counter sequences."""
import importlib.util
import pathlib
import sys
import unittest

path = pathlib.Path(__file__).parents[1] / "custom_components/grundfos_lc231/cycles.py"
spec = importlib.util.spec_from_file_location("lc231_cycles_test", path)
cycles = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = cycles
spec.loader.exec_module(cycles)


def row(starts=100, runtime=2000, last=20):
    return {"p1_demarrages_total": starts, "_p1_runtime_s": runtime,
            "p1_dernier_cycle": last, "p2_demarrages_total": 30,
            "_p2_runtime_s": 900, "p2_dernier_cycle": 30}


class CycleTests(unittest.TestCase):
    def test_completed_cycle_and_weighted_average(self):
        tracker = cycles.CycleTracker()
        old = row()
        new = row(101, 2008, 8)
        out, changed = tracker.observe(new, old, 60, 60, 300)
        self.assertFalse(changed)
        out, changed = tracker.observe(new, new, 120, 60, 300)
        self.assertTrue(changed)
        self.assertEqual(out["p1_duree_cycle_observe"], 8)
        self.assertEqual(out["p1_duree_moyenne_7j"], 8)
        # 2 additional cycles totaling 40 s, not two fictitious individually measured values.
        group = row(103, 2048, 19)
        tracker.observe(group, new, 180, 60, 300)
        out, changed = tracker.observe(group, group, 240, 60, 300)
        self.assertEqual(out["p1_cycles_observes"], 2)
        self.assertEqual(out["p1_duree_cycle_observe"], 20)
        self.assertEqual(out["p1_duree_moyenne_7j"], 16)
        self.assertEqual(out["p1_cycles_7j"], 3)
        self.assertIsNone(out["p2_duree_moyenne_7j"])
        # The next poll must not duplicate the observation.
        out, changed = tracker.observe(group, group, 300, 60, 300)
        self.assertFalse(changed)
        self.assertIsNone(out["p1_duree_cycle_observe"])
    def test_reject_mismatch_and_gap(self):
        tracker = cycles.CycleTracker()
        a, b = row(), row(101, 2008, 15)
        tracker.observe(b, a, 60, 60, 300)
        out, changed = tracker.observe(b, b, 120, 60, 300)
        self.assertFalse(changed)
        self.assertIsNone(out["p1_duree_moyenne_7j"])
        c = row(102, 2028, 20)
        tracker.observe(c, b, 1000, 880, 300)
        out, changed = tracker.observe(c, c, 1060, 60, 300)
        self.assertFalse(changed)
    def test_load_and_prune(self):
        tracker = cycles.CycleTracker()
        tracker.load({"p1": [{"ts": 10, "count": 2, "duration": 30},
                            {"ts": 20, "count": 1, "duration": 7}]})
        x = row()
        out, _ = tracker.observe(x, None, 25, None, 300)
        self.assertEqual(out["p1_duree_moyenne_7j"], 12.33)
        out, _ = tracker.observe(x, None, 25 + cycles.WINDOW_S, None, 300)
        self.assertIsNone(out["p1_duree_moyenne_7j"])

if __name__ == "__main__":
    unittest.main()
