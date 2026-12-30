#!/usr/bin/env python3
"""Collect small, derived facts about the original Windows release that the
PS4 runtime-constraints baseline (task c05) depends on.

Reads the extracted original cache (never committed) and writes a compact JSON
manifest with file sizes/hashes, media-signature spot counts, and the DS4
Steam Input action bindings. No original binaries or media are copied.

Usage:
  python tools/ps4/collect_runtime_inputs.py \
      --original C:/dgps4-cache/original \
      --out analysis/ps4/original_runtime_inputs.json
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys

GAME_REL = os.path.join("PUKEY_GODDESS_SHOT_TRICK")
KEY_FILES = [
    "PUKEY_GODDESS_SHOT_TRICK.exe",
    "PUKEY_GODDESS_SHOT_TRICK/Binaries/Win64/PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe",
    "PUKEY_GODDESS_SHOT_TRICK/Content/Paks/PUKEY_GODDESS_SHOT_TRICK-Windows.pak",
    "PUKEY_GODDESS_SHOT_TRICK/Content/Paks/PUKEY_GODDESS_SHOT_TRICK-Windows.ucas",
    "PUKEY_GODDESS_SHOT_TRICK/Content/Paks/PUKEY_GODDESS_SHOT_TRICK-Windows.utoc",
    "PUKEY_GODDESS_SHOT_TRICK/Content/Paks/global.ucas",
    "PUKEY_GODDESS_SHOT_TRICK/Content/Paks/global.utoc",
    "Engine/Binaries/ThirdParty/Steamworks/Steamv164/Win64/steam_api64.dll",
]

CONTAINERS = [
    "PUKEY_GODDESS_SHOT_TRICK/Content/Paks/PUKEY_GODDESS_SHOT_TRICK-Windows.pak",
    "PUKEY_GODDESS_SHOT_TRICK/Content/Paks/PUKEY_GODDESS_SHOT_TRICK-Windows.ucas",
    "PUKEY_GODDESS_SHOT_TRICK/Content/Paks/global.ucas",
]

MAGICS = {
    "png": b"\x89PNG",
    "mp4_ftyp": b"ftyp",
    "ogg": b"OggS",
    "riff": b"RIFF",
    "fsb5": b"FSB5",
    "bkhd": b"BKHD",
    "id3": b"ID3",
}

EXT_RE = re.compile(
    rb"[A-Za-z0-9_./-]{1,80}\.(uasset|uexp|ubulk|ufont|ini|mp4|webm|wem|bnk|ogg|"
    rb"wav|png|jpg|tga|ttf|otf|locres|uplugin|umap|json|xml|csv|dds|bmp|gif)",
    re.IGNORECASE,
)


def sha256_file(path: str, chunk: int = 8 * 1024 * 1024) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while True:
            b = f.read(chunk)
            if not b:
                break
            h.update(b)
    return h.hexdigest()


def scan_container(path: str) -> dict:
    data = open(path, "rb").read()
    counts = {k: data.count(v) for k, v in MAGICS.items()}
    exts: dict[str, int] = {}
    for m in EXT_RE.finditer(data):
        e = m.group(1).decode("ascii").lower()
        exts[e] = exts.get(e, 0) + 1
    top = sorted(exts.items(), key=lambda kv: (-kv[1], kv[0]))[:24]
    return {
        "bytes": len(data),
        "magic_counts": counts,
        "extension_mention_counts": dict(top),
    }


def parse_steam_input(root: str) -> dict:
    cfg = os.path.join(root, GAME_REL, "Config", "SteamInput")
    out = {"config_dir": "PUKEY_GODDESS_SHOT_TRICK/Config/SteamInput", "files": []}
    if not os.path.isdir(cfg):
        return out
    for name in sorted(os.listdir(cfg)):
        p = os.path.join(cfg, name)
        if os.path.isfile(p):
            out["files"].append({"name": name, "bytes": os.path.getsize(p)})
    actions = os.path.join(cfg, "game_actions_4150720.vdf")
    if os.path.isfile(actions):
        t = open(actions, encoding="utf-8", errors="replace").read()
        out["action_names"] = sorted(set(re.findall(r'"#Action_([A-Za-z_]+)"', t)))
        out["action_set_count"] = len(re.findall(r'"title"\s+"#Set_', t))
    ps4 = os.path.join(cfg, "ps4_controller.vdf")
    if os.path.isfile(ps4):
        t = open(ps4, encoding="utf-8", errors="replace").read()
        bindings = sorted(set(re.findall(r'"binding"\s+"([^"]+)"', t)))
        out["ps4_controller_bindings"] = bindings
        out["ps4_controller_group_modes"] = sorted(
            set(re.findall(r'"mode"\s+"([^"]+)"', t))
        )
        out["ps4_controller_has_touch_gyro_group"] = bool(
            re.search(r'"mode"\s+"(touchpad|gyro|joystick_move_touch)"', t, re.IGNORECASE)
        )
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--original", default=r"C:\dgps4-cache\original")
    ap.add_argument("--out", default="analysis/ps4/original_runtime_inputs.json")
    args = ap.parse_args()
    root = os.path.abspath(args.original)
    if not os.path.isdir(root):
        print(f"original cache not found: {root}", file=sys.stderr)
        return 2

    total_files = 0
    total_bytes = 0
    for dp, _dn, fns in os.walk(root):
        for fn in fns:
            if fn == ".dgps4-core-ready-v1":
                continue
            total_files += 1
            total_bytes += os.path.getsize(os.path.join(dp, fn))

    key = []
    for rel in KEY_FILES:
        p = os.path.join(root, rel.replace("/", os.sep))
        if os.path.isfile(p):
            key.append(
                {
                    "path": rel,
                    "bytes": os.path.getsize(p),
                    "sha256": sha256_file(p),
                }
            )
        else:
            key.append({"path": rel, "missing": True})

    containers = {}
    for rel in CONTAINERS:
        p = os.path.join(root, rel.replace("/", os.sep))
        if os.path.isfile(p):
            containers[rel] = scan_container(p)

    manifest = {
        "schema": 1,
        "task": "c05",
        "source": "original-ue5-core extracted cache (not committed)",
        "original_root_files": total_files,
        "original_root_bytes": total_bytes,
        "key_files": key,
        "container_spot_scan": containers,
        "steam_input": parse_steam_input(root),
        "notes": [
            "Counts are byte-pattern spot checks over container bytes, not a package census.",
            "Authoritative package/chunk inventories are produced by tasks a02-a04/a10/a11.",
        ],
    }
    out = args.out
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    with open(out, "w", encoding="utf-8", newline="\n") as f:
        json.dump(manifest, f, indent=1, sort_keys=True)
        f.write("\n")
    print(f"wrote {out} ({os.path.getsize(out)} bytes)")
    print(f"files={total_files} bytes={total_bytes} key_files={len(key)} containers={len(containers)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
