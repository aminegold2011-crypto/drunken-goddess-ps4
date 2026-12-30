#!/usr/bin/env python3
"""Apply the five documented BCn geometry fixes to a pinned OpenGNM tree.

Task p62 / PS4 texture upload validation.  The pinned OpenGNM commit
``4b295ca54c82c83acf308d1c646a2dfa9ae57350`` calls the block-compressed
expansion path in ``sceGpaComputeSurfaceInfo`` commented out and has four
follow-on geometry inconsistencies that this patch set fixes:

  hunk 1  uncomment the block-compressed expansion (BCn 4/8 bpp -> 64/128 bpp
          per 4x4 block; expandX/expandY = 4, bits *= 16)
  hunk 2  restore ``out->pitch *= expandX`` in ElemLib::RestoreSurfaceInfo
          (the upstream restore multiplies height/pitchalign/heightalign but
          not pitch, so block-compressed mip pitches came back 4x too small)
  hunk 3  propagate the expanded ``bitsperfrag`` and ``isblockcompressed=0``
          into the ``tpcopy`` used by the surface subfunctions
  hunk 4  use ``surfinfo.tileinfo`` / ``surfinfo.tilemode`` in
          sceGpaInitSurfaceContext instead of recomputing tile info with the
          unexpanded bpp (which misclassified micro-tiled mips)
  hunk 5  set ``pOut->tileinfo.arraymode = expTileMode`` in
          ComputeSurfaceInfoMicroTiled before gpaAdjustTileMode so a downgraded
          macro->micro mip keeps consistent tile info and tp.tilemode

Only ``src/gpuaddr/surface.c`` is modified (LF-normalised SHA256
``53a575c1aaffa519021b2a7ccfd36179b1455287a8fa687075337d23beb76d78`` pinned
-> ``8fe732f36dd983052a860cdb56fd1c3cb3b05b8432fcf6a652bb205f7078bb36``
patched).  The script is idempotent: running it on an already patched tree is a
no-op and ``--check`` only reports the patch state.
"""
from __future__ import annotations

import argparse
import hashlib
import sys
from pathlib import Path

# Both hashes are over LF-normalised UTF-8 text so CRLF checkouts behave
# identically to LF checkouts.
PINNED_SURFACE_SHA256 = "53a575c1aaffa519021b2a7ccfd36179b1455287a8fa687075337d23beb76d78"
PATCHED_SURFACE_SHA256 = "8fe732f36dd983052a860cdb56fd1c3cb3b05b8432fcf6a652bb205f7078bb36"


def apply_patch(root: Path) -> str:
    """Patch ``root/src/gpuaddr/surface.c`` in place.  Returns the new state."""
    p = root / "src" / "gpuaddr" / "surface.c"
    if not p.is_file():
        raise SystemExit("surface.c not found under %s" % root)
    text = p.read_bytes().decode("utf-8").replace("\r\n", "\n")
    sha = hashlib.sha256(text.encode("utf-8")).hexdigest()
    if sha == PATCHED_SURFACE_SHA256:
        return "already-patched"
    if sha != PINNED_SURFACE_SHA256:
        raise SystemExit(
            "surface.c LF-normalised sha256 %s is neither the pinned (%s) nor the "
            "patched (%s) file; refusing to guess"
            % (sha, PINNED_SURFACE_SHA256, PATCHED_SURFACE_SHA256))
    s = text

    # hunk 1: enable block-compressed expansion in sceGpaComputeSurfaceInfo
    old = "\t/*if (params->isblockcompressed) {"
    new = "\tif (params->isblockcompressed) {"
    assert old in s, "hunk1a: expansion open not found"
    s = s.replace(old, new, 1)
    old = """\t\tdefault:
\t\t\treturn GPA_ERR_INVALID_ARGS;
\t\t}
\t}*/"""
    new = """\t\tdefault:
\t\t\treturn GPA_ERR_INVALID_ARGS;
\t\t}
\t}"""
    assert old in s, "hunk1b: expansion close not found"
    s = s.replace(old, new, 1)

    # hunk 3: propagate expanded block geometry into tpcopy
    old = """\tGpaTilingParams tpcopy = *params;
\ttpcopy.linearwidth = linearwidth;
\ttpcopy.linearheight = linearheight;
\ttpcopy.lineardepth = lineardepth;
\ttpcopy.basetiledpitch = basePitch;
"""
    new = """\tGpaTilingParams tpcopy = *params;
\ttpcopy.linearwidth = linearwidth;
\ttpcopy.linearheight = linearheight;
\ttpcopy.lineardepth = lineardepth;
\ttpcopy.basetiledpitch = basePitch;
\ttpcopy.bitsperfrag = bitsperelem;
\ttpcopy.isblockcompressed = 0;
"""
    assert old in s, "hunk3: tpcopy block not found"
    s = s.replace(old, new, 1)

    # hunk 2: restore pitch for block-compressed formats
    old = """\t// ElemLib::RestoreSurfaceInfo
\tout->height *= expandY;
\tout->pitchalign *= expandX;
\tout->heightalign *= expandY;
"""
    new = """\t// ElemLib::RestoreSurfaceInfo
\tout->pitch *= expandX;
\tout->height *= expandY;
\tout->pitchalign *= expandX;
\tout->heightalign *= expandY;
"""
    assert old in s, "hunk2: RestoreSurfaceInfo block not found"
    s = s.replace(old, new, 1)

    # hunk 4: consistent tile info/tilemode when initialising surface context
    old = """\tGpaTileInfo tileinfo = {0};
\terr = sceGpaGetTileInfo(
\t    &tileinfo, tp->tilemode, tp->bitsperfrag, tp->numfragsperpixel,
\t    tp->mingpumode
\t);
\tif (err != GPA_ERR_OK) {
\t\treturn err;
\t}

\t*ctx = (GpaSurfaceContext){
\t    .mingpumode = tp->mingpumode,
\t    .tilemode = tp->tilemode,
\t    .tileinfo = tileinfo,
"""
    new = """\tGpaTileInfo tileinfo = surfinfo.tileinfo;

\t*ctx = (GpaSurfaceContext){
\t    .mingpumode = tp->mingpumode,
\t    .tilemode = surfinfo.tilemode,
\t    .tileinfo = tileinfo,
"""
    assert old in s, "hunk4: InitSurfaceContext block not found"
    s = s.replace(old, new, 1)

    # hunk 5: micro-tiled downgraded mip keeps consistent tileinfo.arraymode
    old = """\tGpaError err =
\t    gpaAdjustTileMode(&pOut->tilemode, pIn->tilemode, expTileMode);
\tif (err != GPA_ERR_OK) {
\t\treturn err;
\t}

\treturn GPA_ERR_OK;
}

static GpaError ComputeSurfaceInfoMacroTiled("""
    new = """\tpOut->tileinfo.arraymode = expTileMode;

\tGpaError err =
\t    gpaAdjustTileMode(&pOut->tilemode, pIn->tilemode, expTileMode);
\tif (err != GPA_ERR_OK) {
\t\treturn err;
\t}

\treturn GPA_ERR_OK;
}

static GpaError ComputeSurfaceInfoMacroTiled("""
    assert old in s, "hunk5: ComputeSurfaceInfoMicroTiled block not found"
    s = s.replace(old, new, 1)

    p.write_text(s, encoding="utf-8", newline="\n")
    got = hashlib.sha256(
        p.read_bytes().decode("utf-8").replace("\r\n", "\n").encode("utf-8")).hexdigest()
    if got != PATCHED_SURFACE_SHA256:
        raise SystemExit("patched surface.c sha256 %s != expected %s" % (got, PATCHED_SURFACE_SHA256))
    return "patched"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("root", nargs="?", help="OpenGNM source tree (default: sibling gnm_patched)")
    ap.add_argument("--check", action="store_true", help="only check whether the tree is patched")
    args = ap.parse_args(argv)
    root = Path(args.root) if args.root else Path(__file__).resolve().parent / "gnm_patched"
    if args.check:
        p = root / "src" / "gpuaddr" / "surface.c"
        sha = hashlib.sha256(
            p.read_bytes().decode("utf-8").replace("\r\n", "\n").encode("utf-8")).hexdigest()
        state = ("pinned" if sha == PINNED_SURFACE_SHA256 else
                 "patched" if sha == PATCHED_SURFACE_SHA256 else "unknown")
        print(state, sha)
        return 0 if state == "patched" else 1
    state = apply_patch(root)
    p = root / "src" / "gpuaddr" / "surface.c"
    print("%s %s sha256=%s" % (state, p, hashlib.sha256(p.read_bytes()).hexdigest()))
    return 0


if __name__ == "__main__":
    sys.exit(main())
