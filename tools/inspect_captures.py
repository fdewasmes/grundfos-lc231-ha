#!/usr/bin/env python3
"""Offline verification of actual GENIbus reply hex and recorded object payloads."""
from __future__ import annotations

import argparse
import binascii
import json
from pathlib import Path


def parse_reply(frame_hex: str) -> dict:
    frame = bytes.fromhex(frame_hex)
    if len(frame) < 9 or frame[:1] != b"\x24" or frame[2:5] != b"\xf8\xe7\x0a":
        raise ValueError("Not a class-10 reply of the captured format")
    if len(frame) != frame[1] + 4 or frame[5] != len(frame[6:-2]):
        raise ValueError("Inconsistent telegram length")
    crc = binascii.crc_hqx(frame[1:-2], 0xffff) ^ 0xffff
    if crc != int.from_bytes(frame[-2:], "big"):
        raise ValueError("CRC mismatch")
    apdu = frame[6:-2]
    status = apdu[0]
    if status != 0:
        if len(apdu) != 1:
            raise ValueError("Unexpected refusal layout")
        return {"status": status}
    if len(apdu) < 7:
        raise ValueError("Short object header")
    size = int.from_bytes(apdu[4:7], "big")
    payload = apdu[7:]
    if size != len(payload):
        raise ValueError("Object size mismatch")
    return {"status": status, "type": int.from_bytes(apdu[1:3], "big"),
            "version": apdu[3], "size": size, "data_hex": payload.hex(" ")}


def verify_capture(path: Path) -> dict:
    capture = json.loads(path.read_text(encoding="utf-8"))
    counts = {"observations": 0, "objects_responding": 0, "complete_frames": 0}
    distinct = set()
    for entry in capture["entries"]:
        counts["observations"] += 1
        if entry["status"] == 0:
            distinct.add(entry["ref"])
            if len(bytes.fromhex(entry["data_hex"])) != entry["size"]:
                raise ValueError(f"Inconsistent payload length: {entry['ref']}")
        if "frame_hex" in entry:
            parsed = parse_reply(entry["frame_hex"])
            for field, value in parsed.items():
                if entry[field] != value:
                    raise ValueError(f"Frame/payload mismatch: {entry['ref']} {field}")
            counts["complete_frames"] += 1
    counts["objects_responding"] = len(distinct)
    return counts


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    default = Path(__file__).resolve().parents[1] / "captures/2026-12-20-genibus.json"
    p.add_argument("capture", type=Path, default=default, nargs="?")
    p.add_argument("--ref", help="Show entries for this decimal ID/sub-ID, for example 93/1")
    args = p.parse_args()
    print(json.dumps(verify_capture(args.capture), indent=2))
    if args.ref:
        capture = json.loads(args.capture.read_text(encoding="utf-8"))
        print(json.dumps([e for e in capture["entries"] if e["ref"] == args.ref],
                         ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
