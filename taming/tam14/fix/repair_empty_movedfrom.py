#!/usr/bin/env python3
"""Repair the AssetRipper empty-attribute-text bug in the exported URP DLL.

AssetRipper/Cpp2IL (metadata 29+) serializes the original C# attribute
``[MovedFrom("")]`` on ``UnityEngine.Rendering.Universal.FullScreenPassRendererFeature``
as ``[MovedFrom(null)]``: the CustomAttribute blob's SerString byte is 0xFF
(null) instead of 0x00 (empty string).  Unity 6000.0.85f1's
``ApiUpdater.MovedFromExtractor`` (Tools/Compilation/ApiUpdater/
ApiUpdater.MovedFromExtractor.dll, Program.cs line 85) then executes
``sourceNamespace.Split('.')`` on the null string and throws
NullReferenceException, failing the Bee/Tundra script-compilation graph before
Roslyn/csc ever runs (0 error CS lines produced).

Fix: rewrite the single CustomAttribute blob

    05 01 00 FF 00 00   (prolog 01 00, len-prefixed SerString null, 0 named args)
 -> 05 01 00 00 00 00   (prolog 01 00, len-prefixed SerString empty, 0 named args)

i.e. one byte 0xFF -> 0x00 at offset 319536 in the specific export artifact
produced by Actions run 52770793666 (taming-unity-export artifact 18248449635).
The SHA-256 of the whole assembly before and after is pinned so a different or
updated export fails loudly instead of being silently corrupted.

Usage:
    python repair_empty_movedfrom.py <UnityProject dir containing Assets/Plugins/...>
    python repair_empty_movedfrom.py --dll <path to Unity.RenderPipelines.Universal.Runtime.dll>
    python repair_empty_movedfrom.py --selftest
"""
import hashlib
import os
import sys

DLL_REL = "Assets/Plugins/Unity.RenderPipelines.Universal.Runtime.dll"
ORIGINAL_SHA256 = "061dd3dce9c5f406048034d25ec60278f72066a643ed09ff459e37aea609c8a0"
PATCHED_SHA256 = "de625845260fed4d16fce27ef65e3893d90c20252c79e504e49d5b23801cfe87"
NULL_BLOB = bytes.fromhex("050100ff0000")
EMPTY_BLOB = bytes.fromhex("050100000000")
EXPECTED_OFFSET = 319536  # 0-based offset of the 0xFF byte in the original DLL


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def patch_bytes(data):
    """Return (patched_bytes, changed_bool); raise ValueError on bad input."""
    digest = sha256(data)
    if digest == PATCHED_SHA256:
        return data, False
    if digest != ORIGINAL_SHA256:
        raise ValueError("unexpected sha256 %s (expected %s or %s)"
                         % (digest, ORIGINAL_SHA256, PATCHED_SHA256))
    count = data.count(NULL_BLOB)
    if count != 1:
        raise ValueError("expected exactly one MovedFrom null blob, found %d" % count)
    offset = data.find(NULL_BLOB)
    if offset + 3 != EXPECTED_OFFSET:
        raise ValueError("unexpected blob offset %d (expected byte at %d)" % (offset + 3, EXPECTED_OFFSET))
    patched = data[:offset] + EMPTY_BLOB + data[offset + len(NULL_BLOB):]
    if sha256(patched) != PATCHED_SHA256:
        raise ValueError("patched sha256 mismatch: %s" % sha256(patched))
    return patched, True


def repair_file(path):
    with open(path, "rb") as handle:
        data = handle.read()
    patched, changed = patch_bytes(data)
    if changed:
        tmp = path + ".movedfrom.tmp"
        with open(tmp, "wb") as handle:
            handle.write(patched)
        os.replace(tmp, path)
    return changed


def selftest():
    # Synthetic byte buffer exercising guard branches (no game binary needed).
    fake = bytearray(b"\x00" * 64)
    assert sha256(bytes(fake)) not in (ORIGINAL_SHA256, PATCHED_SHA256)
    try:
        patch_bytes(bytes(fake))
        raise AssertionError("guard did not reject unknown assembly")
    except ValueError as exc:
        assert "unexpected sha256" in str(exc)
    print("selftest OK (hash guard rejects unknown assembly; real DLL checks are in verify_patch.py)")


def main(argv):
    if len(argv) == 2 and argv[1] == "--selftest":
        selftest()
        return 0
    if len(argv) == 3 and argv[1] == "--dll":
        path = argv[2]
    elif len(argv) == 2 and argv[1] not in ("--dll",):
        path = os.path.join(argv[1], *DLL_REL.split("/"))
    else:
        print(__doc__)
        return 2
    if not os.path.isfile(path):
        print("ERROR: missing " + path, file=sys.stderr)
        return 1
    try:
        changed = repair_file(path)
    except ValueError as exc:
        print("ERROR: " + str(exc), file=sys.stderr)
        return 1
    with open(path, "rb") as handle:
        digest = sha256(handle.read())
    print("%s %s sha256=%s" % ("patched" if changed else "already-patched", path, digest))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
