"""Tests for capture preservation, framing, and range limits (no BLE or HA)."""
import json
from pathlib import Path
import unittest

from tools.inspect_captures import parse_reply, verify_capture
from tools.lc231_probe import parse_refs

ROOT = Path(__file__).resolve().parents[1]
CAPTURE = ROOT / "captures/2026-12-20-genibus.json"


class CaptureTests(unittest.TestCase):
    def test_recorded_frames(self):
        self.assertEqual(verify_capture(CAPTURE), {
            "observations": 47, "objects_responding": 34, "complete_frames": 10
        })

    def test_crc_failure(self):
        frame = "24 05 f8 e7 0a 01 04 ee 27"
        with self.assertRaisesRegex(ValueError, "CRC"):
            parse_reply(frame)

    def test_denial(self):
        self.assertEqual(parse_reply("24 05 f8 e7 0a 01 04 ee 26"), {"status": 4})

    def test_exact_capture_latest_stats(self):
        entries = json.loads(CAPTURE.read_text())["entries"]
        p1 = [e for e in entries if e["ref"] == "93/1"][-1]
        data = bytes.fromhex(p1["data_hex"])
        self.assertEqual(int.from_bytes(data[:4], "big"), 33402)
        self.assertEqual(int.from_bytes(data[8:12], "big"), 633070)
        self.assertEqual(int.from_bytes(data[16:20], "big"), 8)


class ProbeTests(unittest.TestCase):
    def test_ranges(self):
        self.assertEqual(parse_refs(["93/0-2", "93/2", "90/3"]),
                         [(93, 0), (93, 1), (93, 2), (90, 3)])

    def test_limited(self):
        for args in (["93/0-25"], ["256/0"], ["93/65536"], ["93/5-2"],
                     ["93/0-24", "90/3"]):
            with self.subTest(args=args), self.assertRaises(ValueError):
                parse_refs(args)
