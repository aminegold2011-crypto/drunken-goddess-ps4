#!/usr/bin/env python3
"""Compare two MP4 files at the sample-table level (agent-54, par09 P09-B).

Prints a compact JSON summary: boxes, per-track (vide/soun) sample counts,
sample-size table diffs, mdat payload lengths and first differing mdat byte.

Used to show that the Server-2025 uniform720 regeneration of the 3 audible OP
movies differs from the shipped canonical payloads ONLY in AAC ('soun') sample
sizes/payload; the video ('vide') sample-size table is identical (973/973).

Usage:
  python compare_mp4_samples.py A.mp4 B.mp4 [--json-out out.json]
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os


def iter_boxes(data: bytes, start: int, end: int):
    pos = start
    while pos + 8 <= end:
        size = int.from_bytes(data[pos:pos + 4], "big")
        typ = data[pos + 4:pos + 8].decode("latin1")
        hdr = 8
        if size == 1:
            if pos + 16 > end:
                break
            size = int.from_bytes(data[pos + 8:pos + 16], "big")
            hdr = 16
        elif size == 0:
            size = end - pos
        if size < 8 or pos + size > end:
            break
        yield typ, pos, size, hdr
        pos += size


def find_path(data: bytes, start: int, end: int, path: list[str]):
    for typ, pos, size, hdr in iter_boxes(data, start, end):
        if typ == path[0]:
            if len(path) == 1:
                return pos, size, hdr
            return find_path(data, pos + hdr, pos + size, path[1:])
    return None


def parse_mp4(path: str) -> dict:
    data = open(path, "rb").read()
    top = [(t, p, s) for t, p, s, _ in iter_boxes(data, 0, len(data))]
    moov = [(p, s, h) for t, p, s, h in iter_boxes(data, 0, len(data)) if t == "moov"]
    tracks = []
    if moov:
        mpos, msize, mhdr = moov[0]
        for typ, tpos, tsize, thdr in iter_boxes(data, mpos + mhdr, mpos + msize):
            if typ != "trak":
                continue
            tstart, tend = tpos + thdr, tpos + tsize
            hdlr = find_path(data, tstart, tend, ["mdia", "hdlr"])
            handler = (
                data[hdlr[0] + hdlr[2] + 8:hdlr[0] + hdlr[2] + 12].decode("latin1")
                if hdlr else "?"
            )
            stsz = find_path(data, tstart, tend, ["mdia", "minf", "stbl", "stsz"])
            sizes = []
            if stsz:
                sp = stsz[0] + stsz[2]
                ss = int.from_bytes(data[sp + 4:sp + 8], "big")
                cnt = int.from_bytes(data[sp + 8:sp + 12], "big")
                if ss == 0:
                    sizes = [int.from_bytes(data[sp + 12 + 4 * i:sp + 16 + 4 * i], "big") for i in range(cnt)]
                else:
                    sizes = [ss] * cnt
            tracks.append({"handler": handler, "samples": len(sizes), "total_bytes": sum(sizes), "sizes": sizes})
    mdat = [(p, s, h) for t, p, s, h in iter_boxes(data, 0, len(data)) if t == "mdat"]
    out = {
        "path": os.path.basename(path),
        "bytes": len(data),
        "sha256": hashlib.sha256(data).hexdigest(),
        "top_level_boxes": [[t, p, s] for t, p, s in top],
        "tracks": [{k: v for k, v in tr.items() if k != "sizes"} for tr in tracks],
    }
    if mdat:
        out["mdat_payload_offset"] = mdat[0][0] + mdat[0][2]
        out["mdat_payload_bytes"] = mdat[0][1] - mdat[0][2]
    out["_data"] = data
    out["_tracks"] = tracks
    return out


def compare(a_path: str, b_path: str) -> dict:
    a = parse_mp4(a_path)
    b = parse_mp4(b_path)
    da, db = a.pop("_data"), b.pop("_data")
    ta_list, tb_list = a.pop("_tracks"), b.pop("_tracks")
    res = {"a": a, "b": b, "tracks": []}
    for ta, tb in zip(ta_list, tb_list):
        entry = {"handler": ta["handler"], "samples_a": ta["samples"], "samples_b": tb["samples"]}
        if ta["samples"] == tb["samples"]:
            diffs = [(i, x, y) for i, (x, y) in enumerate(zip(ta["sizes"], tb["sizes"])) if x != y]
            entry.update({
                "sample_size_diffs": len(diffs),
                "sample_size_total_delta": sum(y - x for _, x, y in diffs),
                "first_size_diffs": diffs[:10],
            })
        res["tracks"].append(entry)
    if a.get("mdat_payload_offset") is not None and b.get("mdat_payload_offset") is not None:
        ma, mb = a["mdat_payload_offset"], b["mdat_payload_offset"]
        na, nb = a["mdat_payload_bytes"], b["mdat_payload_bytes"]
        n = min(na, nb)
        first = next((i for i in range(n) if da[ma + i] != db[mb + i]), None)
        res["mdat"] = {
            "payload_bytes_a": na, "payload_bytes_b": nb,
            "first_diff_offset_rel": first,
            "prefix_identical": first is None,
        }
    return res


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("a")
    ap.add_argument("b")
    ap.add_argument("--json-out")
    args = ap.parse_args()
    res = compare(args.a, args.b)
    text = json.dumps(res, indent=1)
    if args.json_out:
        open(args.json_out, "w", encoding="utf-8").write(text + "\n")
    print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
