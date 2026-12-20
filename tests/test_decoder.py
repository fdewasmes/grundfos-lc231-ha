"""Offline unit tests based on the recorded LC231 packets."""
import importlib.util
import pathlib
import struct
import sys
import unittest

path = pathlib.Path(__file__).parents[1] / "custom_components/grundfos_lc231/decoder.py"
spec = importlib.util.spec_from_file_location("lc231_decoder_test", path)
decoder = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = decoder
spec.loader.exec_module(decoder)


def sample():
    return {
        "level": bytes.fromhex("3c e6 66 31 00 00 01 00 00 c0 00 00 00"),
        "thresholds": bytes.fromhex(
            "00 00 07 00 01 00 01 00 00 3c 23 d7 0a 3e 19 99 9a "
            "3e b3 33 33 3e e6 66 66 3f 00 00 00 00 0a 00 00"),
        "alarms": bytes.fromhex("00 00"),
        "warnings": bytes.fromhex("00 00"),
        "energy": bytes.fromhex(
            "41 b4 c9 99 b1 e0 00 00 00 00 00 00 00 02 00 00 00 00 "
            "41 a1 d1 bb 0f c0 00 00 00 00 00 00 41 a7 c1 78 54 00 00 00"),
        "p1": bytes.fromhex(
            "00 00 82 79 00 00 00 01 00 09 a8 e6 00 00 00 14 "
            "00 00 00 14 00 00 00 f8 06 fc f8 c9"),
        "p2": bytes.fromhex(
            "00 00 31 41 00 00 00 00 00 0d 39 98 00 00 00 00 "
            "00 00 00 00 00 00 00 f8 06 fc f8 c9"),
    }


class DecodeTests(unittest.TestCase):
    def test_capture(self):
        data = decoder.decode(sample())
        self.assertEqual(data["niveau"], 2.81)
        self.assertEqual(data["seuils_cm"], [1, 15, 35, 45, 50])
        self.assertAlmostEqual(data["energie"], 96.876778, places=5)
        self.assertEqual(data["p1_demarrages_total"], 33401)
        self.assertEqual(data["p2_demarrages_total"], 12609)
        self.assertEqual(data["p1_dernier_cycle"], 20)
        self.assertEqual(data["p1_duree_totale"], round(633062 / 3600, 6))
        self.assertEqual(data["p2_duree_totale"], round(866712 / 3600, 6))
        self.assertEqual(data["mots_alarme"], [])
    def test_confirmed_capture(self):
        payload = sample()
        payload["p1"] = bytes.fromhex(
            "00 00 82 7a 00 00 00 02 00 09 a8 ee 00 00 00 1c "
            "00 00 00 08 00 00 00 f8 06 fd c0 55")
        payload["p2"] = bytes.fromhex(
            "00 00 31 41 00 00 00 00 00 0d 39 98 00 00 00 00 "
            "00 00 00 00 00 00 00 f8 06 fd c0 55")
        data = decoder.decode(payload)
        self.assertEqual(data["p1_demarrages_total"], 33402)
        self.assertEqual(data["_p1_runtime_s"], 633070)
        self.assertEqual(data["p1_dernier_cycle"], 8)
        self.assertEqual(data["p1_compteur_brut_6"], 2)
        self.assertEqual(data["p1_duree_brute_12"], 28)
        self.assertNotIn("p1_demarrages_jour", data)
        self.assertAlmostEqual(data["p1_energie"], 41.521887, places=5)
        self.assertAlmostEqual(data["p1_energie"]+data["p2_energie"], data["energie"], places=5)
    def test_alarm(self):
        payload = sample()
        payload["alarms"] = bytes.fromhex("00 01 00 a5 00 00")
        self.assertEqual(decoder.decode(payload)["mots_alarme"], [1, 165])
    def test_invalid_level(self):
        payload = sample()
        payload["level"] = struct.pack(">f", float("nan")) + bytes(9)
        with self.assertRaises(ValueError):
            decoder.decode(payload)
    def test_bad_length(self):
        payload = sample()
        payload["p2"] = bytes(12)
        with self.assertRaises(ValueError):
            decoder.decode(payload)
    def test_intervals(self):
        old = decoder.decode(sample())
        current = dict(old, p1_demarrages_total=33403, p2_demarrages_total=12610)
        self.assertEqual(decoder.detect_cycles(current, old),
                         {"p1_demarrages_intervalle": 2, "p2_demarrages_intervalle": 1})
        self.assertEqual(decoder.detect_cycles(current, None),
                         {"p1_demarrages_intervalle": None, "p2_demarrages_intervalle": None})
        reset = dict(current, p1_demarrages_total=0)
        self.assertIsNone(decoder.detect_cycles(reset, old)["p1_demarrages_intervalle"])


if __name__ == "__main__":
    unittest.main()
