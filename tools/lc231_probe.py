#!/usr/bin/env python3
"""Read only selected GENIbus class-10 objects on the LC231 (grundfos-ble==0.6.0)."""
from __future__ import annotations

import argparse
import asyncio
import json
import sys


def parse_refs(tokens: list[str]) -> list[tuple[int, int]]:
    """Natural decimal ID/sub-ID or ID/first-last list, up to 25 unique GETs."""
    refs: list[tuple[int, int]] = []
    for token in tokens:
        try:
            raw_id, raw_sub = token.split("/", 1)
            obj = int(raw_id)
            if "-" in raw_sub:
                raw_first, raw_last = raw_sub.split("-", 1)
                first, last = int(raw_first), int(raw_last)
            else:
                first = last = int(raw_sub)
        except ValueError as exc:
            raise ValueError(f"Invalid reference: {token}") from exc
        if not (0 <= obj <= 255 and 0 <= first <= last <= 65535):
            raise ValueError(f"Invalid reference: {token}")
        if last - first + 1 > 25:
            raise ValueError("A probe is limited to 25 references.")
        for sub in range(first, last + 1):
            if (obj, sub) not in refs:
                refs.append((obj, sub))
            if len(refs) > 25:
                raise ValueError("A probe is limited to 25 references.")
    return refs


async def run(args: argparse.Namespace) -> int:
    # _connected is a private upstream CLI helper, pinned to version 0.6.0.
    # This utility uses GET only. It never uses the transport to emit a SET.
    from grundfos_ble.cli import _connected
    from grundfos_ble.exceptions import GrundfosError
    from grundfos_ble.genibus.objects import ObjectRef
    from grundfos_ble.registry.base import ObjectSpec

    results = []
    async with _connected(args) as (pump, recorder):
        recorder.label = "lc231-selective-readonly-probe"
        for obj, sub in args.parsed_refs:
            ref = f"{obj}/{sub}"
            try:
                reply = await pump.get_object(ObjectSpec(
                    key=ref, ref=ObjectRef(obj, sub), type=None, version=None,
                    description="Diagnostic GET, unknown layout",
                ))
                header = reply.header
                record = {
                    "ref": ref, "status": header.status,
                    "type": header.type, "version": header.version,
                    "size": header.size, "data_hex": bytes(reply.data).hex(" "),
                }
                results.append(record)
            except GrundfosError as exc:
                # A refusal and a communication error are different. Do not invent status bytes.
                results.append({"ref": ref, "error_type": type(exc).__name__, "error": str(exc)})
            await asyncio.sleep(.15)
    print(json.dumps(results, ensure_ascii=False, indent=2))
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("address", help="BLE MAC, or UUID if required by upstream on macOS")
    parser.add_argument("refs", nargs="+", help="Examples: 90/0 90/3 93/1 93/2 or 93/0-20")
    args = parser.parse_args()
    try:
        args.parsed_refs = parse_refs(args.refs)
        return asyncio.run(run(args))
    except (ValueError, ImportError) as exc:
        parser.error(str(exc))
    except KeyboardInterrupt:
        return 130
    except Exception as exc:
        print(f"Probe failed: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
