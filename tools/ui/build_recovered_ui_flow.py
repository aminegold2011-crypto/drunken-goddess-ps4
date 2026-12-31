#!/usr/bin/env python3
"""Deterministic generator for the p10 UI recovery deliverables.

Consumes committed inputs under analysis/ui/inputs/**, the recovered runtime
layout bundle, 101 per-package widget layouts, lifted UMG bytecode, localization,
font/texture/video/audio manifests and extracted gameplay datasets, and writes:

  analysis/ui/recovered_ui_flow.json   (dgps4.recovered_ui_flow/1)
  analysis/ui/widget_assets_map.json   (dgps4.widget_assets_map/1)
  tests/ui/goldens/screen_trees.json   (dgps4.screen_tree_golden/1)

Outputs are byte-deterministic: sorted keys and lists, UTF-8, indent=1, LF,
single trailing newline, no timestamps and no absolute host paths.

Usage:
  python tools/ui/build_recovered_ui_flow.py            # write outputs
  python tools/ui/build_recovered_ui_flow.py --check    # verify outputs match
"""
from __future__ import annotations

import argparse
import hashlib
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from ui_recovery_common import (  # noqa: E402
    OUT_FLOW,
    OUT_GOLDEN,
    OUT_MAP,
    REPO,
    UiData,
    dump_json,
)
from ui_recovery_flow import build_flow_doc, compute_asset_breakdown  # noqa: E402
from ui_recovery_map import build_golden, build_widget_map  # noqa: E402


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--check", action="store_true", help="verify on-disk outputs are byte-identical")
    args = ap.parse_args(argv)

    data = UiData()
    breakdown = compute_asset_breakdown(data)
    flow_doc = build_flow_doc(data)
    map_doc = build_widget_map(data, breakdown)
    golden_doc = build_golden(data)

    outputs = [
        (OUT_FLOW, dump_json(flow_doc)),
        (OUT_MAP, dump_json(map_doc)),
        (OUT_GOLDEN, dump_json(golden_doc)),
    ]

    mismatch = False
    for rel, payload in outputs:
        target = REPO / rel
        digest = hashlib.sha256(payload).hexdigest()
        if args.check:
            if not target.exists():
                print(f"MISSING {rel}")
                mismatch = True
                continue
            current = target.read_bytes()
            if current != payload:
                print(f"MISMATCH {rel} expected_sha256={digest} on_disk_sha256={hashlib.sha256(current).hexdigest()}")
                mismatch = True
            else:
                print(f"OK {rel} bytes={len(payload)} sha256={digest}")
        else:
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(payload)
            print(f"WROTE {rel} bytes={len(payload)} sha256={digest}")
    if args.check:
        return 1 if mismatch else 0
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
