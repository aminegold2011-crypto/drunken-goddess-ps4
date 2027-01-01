#!/usr/bin/env python3
"""agent-39 par01 P01-B: fresh-download uroot manifest/diff + ELF extraction audit.

Inputs: two PkgTool.Core pkg_extract outputs (canonical c1d9a22a, interim 6c411665).
Outputs: JSON manifest/diff + extracted ELFs into out dir.
"""
from __future__ import annotations
import argparse, hashlib, json, struct, sys
from pathlib import Path

def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        while True:
            b = f.read(8 << 20)
            if not b: break
            h.update(b)
    return h.hexdigest()

def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()

def manifest(root: Path):
    out = {}
    for p in sorted(root.rglob("*")):
        if p.is_file():
            rel = p.relative_to(root).as_posix()
            out[rel] = {"size": p.stat().st_size, "sha256": sha256_file(p)}
    return out

def find_elf(eboot: Path):
    data = eboot.read_bytes()
    # FSELF eboot: ELF is embedded; find 0x7f 'E' 'L' 'F' occurrences
    offs = []
    start = 0
    while True:
        i = data.find(b"\x7fELF", start)
        if i < 0: break
        offs.append(i)
        start = i + 4
    return data, offs

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--canon-uroot", required=True)
    ap.add_argument("--interim-uroot", required=True)
    ap.add_argument("--out-dir", required=True)
    a = ap.parse_args()
    out = Path(a.out_dir); out.mkdir(parents=True, exist_ok=True)
    res = {}
    for label, root in (("canonical", Path(a.canon_uroot)), ("interim", Path(a.interim_uroot))):
        m = manifest(root)
        (out / f"manifest_{label}.json").write_text(json.dumps(m, indent=0), encoding="utf-8")
        sizes = {}
        for rel, e in m.items():
            top = rel.split("/", 1)[0] if "/" in rel else "(root)"
            sizes.setdefault(top, [0, 0]); sizes[top][0] += 1; sizes[top][1] += e["size"]
        res[label] = {"files": len(m), "bytes": sum(e["size"] for e in m.values()), "top": sizes}
        # boot pins
        pins = {}
        for rel, want_prefix in (
            ("analysis/gameplay/blueprint_probe.json", "f65d1295"),
            ("analysis/gameplay/extracted/event_scripts/title.json", "f393fbe3"),
            ("analysis/video/video_inventory.json", "a706f8b9"),
        ):
            e = m.get(rel)
            pins[rel] = None if e is None else {"size": e["size"], "sha256": e["sha256"], "prefix_ok": e["sha256"].startswith(want_prefix)}
        res[label]["boot_pins"] = pins
        for rel in ("assets/prepared_movies_manifest.json", "analysis/video/prepared_movies_manifest.json",
                    "data/config/boot_config.json", "analysis/fonts/font_atlas_manifest.json",
                    "data/ui/font_manifest.json", "analysis/ui/runtime/ui_texture_index.json",
                    "analysis/ui/runtime/p18_flow_bindings.json", "analysis/gameplay/story_bundle.json",
                    "data/audio/audio_cue_manifest.json", "assets/manifest.json"):
            e = m.get(rel)
            res[label][rel] = None if e is None else {"size": e["size"], "sha256": e["sha256"]}
        # shaders present
        res[label]["shader_files"] = sorted(k for k in m if k.startswith("assets/shaders/"))
        # eboot ELF extraction
        eb = root / "eboot.bin"
        if eb.is_file():
            data, offs = find_elf(eb)
            info = {"eboot_size": len(data), "eboot_sha256": sha256_bytes(data), "elf_magic_offsets": offs}
            if offs:
                # locate end of ELF: find max of section header end / program header end
                best = None
                for off in offs:
                    e = data[off:]
                    if len(e) < 64 or e[4] != 2: continue
                    e_shoff = struct.unpack_from("<Q", e, 40)[0]
                    e_shentsize = struct.unpack_from("<H", e, 58)[0]
                    e_shnum = struct.unpack_from("<H", e, 60)[0]
                    e_phoff = struct.unpack_from("<Q", e, 32)[0]
                    e_phentsize = struct.unpack_from("<H", e, 54)[0]
                    e_phnum = struct.unpack_from("<H", e, 56)[0]
                    end = max(e_shoff + e_shentsize * e_shnum, e_phoff + e_phentsize * e_phnum)
                    # also walk section headers for max offset+size
                    for i in range(e_shnum):
                        sh = e_shoff + i * e_shentsize
                        if sh + 40 > len(e): break
                        sh_type = struct.unpack_from("<I", e, sh + 4)[0]
                        sh_off = struct.unpack_from("<Q", e, sh + 24)[0]
                        sh_size = struct.unpack_from("<Q", e, sh + 32)[0]
                        if sh_type != 8:  # SHT_NOBITS has no file space
                            end = max(end, sh_off + sh_size)
                    candidate = {"offset": off, "elf_end": end, "size": end}
                    if best is None or end > best["elf_end"]:
                        best = candidate
                if best:
                    elf = data[best["offset"]: best["offset"] + best["elf_end"]]
                    elf_path = out / f"eboot_embedded_{label}.elf"
                    elf_path.write_bytes(elf)
                    info["elf"] = {"offset": best["offset"], "size": len(elf), "sha256": sha256_bytes(elf), "path": str(elf_path)}
                    toks = [b"/app0/assets/shaders", b"C:/Program Files/Git", b"Program Files/Git/app0", b"C:/dgps4", b"C:\\dgps4", b"/app0/", b"app0/assets/shaders"]
                    info["elf_tokens"] = {t.decode("latin1"): elf.count(t) for t in toks}
                    # context around /app0/assets/shaders occurrence(s)
                    ctx = []
                    i = 0
                    while True:
                        j = elf.find(b"app0/assets/shaders", i)
                        if j < 0: break
                        ctx.append(repr(elf[max(0, j-4): j+len(b"app0/assets/shaders")+4]))
                        i = j + 1
                    info["shader_path_context"] = ctx
                    for nm in (b"openh264", b"OpenH264", b"isomedia", b"libavcodec", b"ffmpeg", b"FFmpeg", b"swdec", b"h264"):
                        c = elf.count(nm)
                        if c: info.setdefault("codec_tokens", {})[nm.decode("latin1")] = c
            res[label]["eboot"] = info
    # diff
    mc = json.loads((out / "manifest_canonical.json").read_text())
    mi = json.loads((out / "manifest_interim.json").read_text())
    only_c = sorted(set(mc) - set(mi)); only_i = sorted(set(mi) - set(mc))
    diff = sorted(k for k in set(mc) & set(mi) if mc[k] != mi[k])
    res["diff"] = {"only_canonical": only_c, "only_interim": only_i, "changed": [{"path": k, "canonical": mc[k], "interim": mi[k]} for k in diff]}
    (out / "uroot_compare.json").write_text(json.dumps(res, indent=1), encoding="utf-8")
    print(json.dumps({k: (v if k == "diff" else {kk: vv for kk, vv in v.items() if kk in ("files", "bytes", "top", "boot_pins", "eboot")}) for k, v in res.items()}, indent=1)[:6000])

if __name__ == "__main__":
    main()
