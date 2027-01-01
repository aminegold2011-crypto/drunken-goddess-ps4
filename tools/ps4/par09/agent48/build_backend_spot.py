import hashlib, json, os

files = {
    "canonical_elf": r"C:\dgps4-a48\work\par09\canon\canon_a1b86d9f.elf",
    "canonical_eboot": r"C:\dgps4-a48\work\par09\canon\eboot.bin",
    "cand961_elf": r"C:\dgps4-a48\work\par09\canon\cand961_881542f9.elf",
    "cand961_eboot": r"C:\dgps4-a48\work\par09\canon\cand961_eboot_18424a6a.bin",
}
pins = {
    "canonical_elf": "a1b86d9f9535428e85a8eb0a7fd7a9049558e1f8f3ee342b67a33d3babf549b7",
    "canonical_eboot": "38ff5b9ef7352b13c3d36c1678b983803f69380ab7b27dea4418f623e5d1eb70",
    "cand961_elf": "881542f990d92e116d967c2e5bacb7685650d7226cb15099ac53bf41280dc11d",
    "cand961_eboot": "18424a6ae4c02387e4dcac7ec5e8486aec6a426417641ec3412767ed307118dd",
}
tokens = [
    b"CWelsDecoder", b"WelsCreateDecoder", b"WelsRequestMem",
    b"ps4-openh264-software-decode", b"OpenH264 decode hook: decoder produced only",
    b"OpenH264 v2.6.0 software decode hook", b"DG_VIDEO_ENABLE_OPENH264=OFF",
    b"DG_VIDEO_ENABLE_OPENH264=ON", b"ps4-ffmpeg-software-decode",
    b"avcodec_open2", b"avcodec_send_packet",
]
out = {"row": "P09-C spot check (agent-48 independent local rescan of peer-staged binaries)",
       "note": "canonical ELF/eboot and cand961 ELF/eboot copied over SSH from agent-4 work/p93_a4; hashes re-pinned locally. Canonical PKG c1d9a22a and cand961 PKG 961a4c82 are not staged on agent-48; PKG pins are owner/P09-D evidence.",
       "files": {}}
for name, path in files.items():
    b = open(path, "rb").read()
    h = hashlib.sha256(b).hexdigest()
    d = {"path": path, "bytes": len(b), "sha256": h, "pin_match": h == pins[name],
         "token_counts": {t.decode(): b.count(t) for t in tokens}}
    if name.endswith("elf"):
        d["elf_magic"] = b[:4] == b"\x7fELF"
    out["files"][name] = d
print(json.dumps(out, indent=1))
open(r"C:\dgps4-a48\repo\reports\evidence\par09\agent48\p09_backend_spot.json", "w", encoding="utf-8").write(json.dumps(out, indent=1) + "\n")
