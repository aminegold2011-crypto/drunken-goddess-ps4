#!/usr/bin/env python3
"""Fresh extraction of the 31 scoring-related cooked packages from the original
IoStore containers (own utoc parser + exe-resident Oodle via fresh_iostore.py).

Writes raw uasset files to work/par03_e/raw_uassets/ (never committed) and a
manifest with chunk ids, logical offsets, block ranges, physical block spans,
sha256 and size.
"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from fresh_iostore import Oodle, Utoc, PAKS, UCAS, UTOC  # noqa: E402

REPO = Path(r"C:\dgps4-a57\work\cand_par03e")
OUT = Path(__file__).resolve().parent / "raw_uassets"
MANIFEST = Path(__file__).resolve().parent / "fresh_extract_manifest.json"


def target(name: str) -> bool:
    if name in ("/Game/Bacchus/Gameplay/MainGame/DT_PlayerLevelStatus",
                "/Game/Bacchus/Gameplay/MainGame/DA_MainGameRule"):
        return True
    if "/Game/Bacchus/Gameplay/MainGame/Level/DA_GameLevel_" in name:
        return True
    if "/Game/Bacchus/Gameplay/MainGame/SkillItem/DA_SkillItemV2_" in name:
        return True
    if name.endswith("/DA_SkillItem_0006") or name.endswith("/DA_SkillItem_0007") or name.endswith("/DA_SkillItem_0008"):
        return True
    if "/Game/Bacchus/Gameplay/MainGame/KeyItem/DA_KeyItem_" in name:
        return True
    return False


def main() -> int:
    toc = Utoc()
    oo = Oodle()
    ucas = UCAS.read_bytes()
    packages = []
    for line in (REPO / "analysis" / "iostore" / "packages.jsonl").read_text(encoding="utf-8").splitlines():
        rec = json.loads(line)
        if target(rec["package_path"]):
            packages.append(rec)
    packages.sort(key=lambda r: r["package_path"])
    print(f"target packages: {len(packages)}")
    OUT.mkdir(exist_ok=True)
    results = []
    for rec in packages:
        if len(rec["chunks"]) != 1:
            raise RuntimeError(f"unexpected chunks for {rec['package_path']}: {len(rec['chunks'])}")
        ch = rec["chunks"][0]
        idx = ch["toc_index"]
        cid, off, ln = toc.entry(idx)
        assert cid == ch["id"], (rec["package_path"], cid, ch["id"])
        assert off == ch["offset"] and ln == ch["length"], (rec["package_path"], off, ln, ch)
        assert ch["type"] == "ExportBundleData"
        bs = toc.block_size
        assert off % bs == 0, "chunk not block aligned"
        first = off // bs
        nblk = (ln + bs - 1) // bs
        blocks = toc.blocks[first:first + nblk]
        out = b""
        block_ev = []
        for bi, (boff, csize, usize, method) in enumerate(blocks, start=first):
            raw = ucas[boff:boff + csize]
            if len(raw) != csize:
                raise RuntimeError("short ucas read")
            if method == 0:
                dec = raw
            elif method == 1:
                dec = oo.decompress(raw, usize)
            else:
                raise RuntimeError(f"unknown method {method}")
            if len(dec) != usize:
                raise RuntimeError("bad decompressed length")
            out += dec
            block_ev.append({"block_index": bi, "ucas_offset": boff, "compressed_size": csize,
                             "uncompressed_size": usize, "method": toc.method_names[method]})
        data = out[:ln]
        assert len(data) == ln
        sha = hashlib.sha256(data).hexdigest()
        fname = rec["package_path"].rsplit("/", 1)[1] + ".uasset"
        (OUT / fname).write_bytes(data)
        results.append({
            "package_path": rec["package_path"],
            "file": fname,
            "toc_index": idx,
            "chunk_id": cid,
            "logical_offset": off,
            "length": ln,
            "block_start": first,
            "block_count": nblk,
            "blocks": block_ev,
            "raw_uasset_sha256": sha,
            "raw_uasset_size": len(data),
            "first16_hex": data[:16].hex(),
        })
        print(f"{rec['package_path']}  toc={idx} len={ln} sha={sha[:16]}... blocks={nblk}")
    doc = {
        "schema": "dgps4.par03e.fresh_extract/1",
        "source_utoc": {"path": str(UTOC), "bytes": UTOC.stat().st_size,
                        "sha256": hashlib.sha256(UTOC.read_bytes()).hexdigest()},
        "source_ucas": {"path": str(UCAS), "bytes": UCAS.stat().st_size,
                        "sha256": hashlib.sha256(ucas).hexdigest()},
        "toc_header": {"version": toc.version, "entries": toc.n, "blocks": toc.block_count,
                       "block_size": toc.block_size, "methods": toc.method_names,
                       "dir_index_size": toc.dir_index_size, "dir_index_off": toc.dir_index_off},
        "oodle_rva": 0x61CBDA0,
        "packages": results,
    }
    MANIFEST.write_text(json.dumps(doc, indent=1), encoding="utf-8")
    print("wrote", MANIFEST, len(results), "packages")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
