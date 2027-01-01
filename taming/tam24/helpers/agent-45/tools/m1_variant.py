#!/usr/bin/env python3
"""Compile-verify the agent-42 suggested M1Massage explicit-ctor fix variant and
cross-check its sha256 against the agent-42 evidence claim."""
import hashlib, json, shutil, subprocess, sys
from pathlib import Path

WORK = Path(r"C:\dgps4-a45\work\tam24_m45")
OUT = WORK / "evidence"
BASE = Path(r"C:\taming\baseline_wave3")
REPO = Path(r"C:\dgps4-a45\repo")


def blob(ref):
    return subprocess.run(["git", "-C", str(REPO), "cat-file", "blob", ref], capture_output=True, check=True).stdout


def main():
    owner = blob("origin/agent-57/tam22:taming/tam22/overrides/Assets/Scripts/Assembly-CSharp/M1Massage.cs")
    txt = owner.decode("utf-8")
    assert txt.rstrip().endswith("}")
    idx = txt.rstrip().rfind("}")
    ctor = ("\n\tpublic M1Massage()\n\t{\n\t\tactions = new List<M1Action>();\n"
            "\t\tundressPushed = new bool[2];\n\t}\n\n")
    fixed = (txt[:idx].rstrip() + "\n" + ctor + "}\n").encode("utf-8")
    print("a42-style variant: bytes", len(fixed), "sha256", hashlib.sha256(fixed).hexdigest())
    print("crlf variant sha256:", hashlib.sha256(fixed.replace(b"\n", b"\r\n")).hexdigest())

    # build tree and compile
    dst = WORK / "trees" / "solo_M1Massage_a42fix"
    if dst.exists():
        shutil.rmtree(dst)
    shutil.copytree(BASE, dst)
    (dst / "M1Massage.cs").write_bytes(fixed)
    log = OUT / "solo_M1Massage_a42fix.log"
    js = OUT / "solo_M1Massage_a42fix.json"
    r = subprocess.run([sys.executable, r"C:\taming\tools\compile_real.py", "--src", str(dst),
                        "--log", str(log), "--json", str(js)], capture_output=True, text=True, timeout=900)
    print("compile rc", r.returncode, r.stdout.strip()[:300])
    j = json.loads(js.read_text(encoding="utf-8"))
    print("metrics:", {k: j[k] for k in ("sources", "refs", "errors", "files_with_errors", "files_zero_error", "files_zero_error_zero_markers")})
    print("markers total:", sum(j["per_file_markers"].values()))
    # cross-check sha claims in a42 evidence
    ev = blob("origin/agent-42/help-tam24:taming/tam24/helpers/agent-42/evidence/m1massage_ctor_bug.json").decode("utf-8", "replace")
    print("a42 evidence mentions 63a1247e:", "63a1247e" in ev)
    import re
    for m in re.finditer(r"[0-9a-f]{64}", ev):
        pass
    print("a42 evidence sha256 values:", sorted(set(re.findall(r"[0-9a-f]{64}", ev)))[:8])

    # CRLF variant compile? same Roslyn result expected; report sha only
    rec = {
        "schema": "tam24-m1massage-fix-variants/1",
        "owner": {"sha256": hashlib.sha256(owner).hexdigest(), "bytes": len(owner), "lines": len(owner.decode().splitlines())},
        "a49_committed_fix": {"sha256": "1d0a855d926898ebf2f103a2281c29ef65a07162ac829d3ce02596d4a5849259",
                              "bytes": 17552, "lines": 643, "crlf": False,
                              "crlf_equivalent_sha256": "629edad9cf9c9252551da72b758a187cf25dd8688f890bfacef0e9d428855f59",
                              "crlf_equivalent_bytes": 18195,
                              "note": "a49 README/report/evidence cite the CRLF-local sha 629edad9 (18,195 B); the committed blob abc2db99 is LF-normalized (1d0a855d, 17,552 B) with identical content. Addendum uses committed blob 1d0a855d. Compile solo: 101e/241mk -> 0e/0mk."},
        "a42_style_explicit_ctor_fix": {"sha256": hashlib.sha256(fixed).hexdigest(), "bytes": len(fixed),
                                        "lines": len(fixed.decode().splitlines()),
                                        "crlf_equivalent_sha256": hashlib.sha256(fixed.replace(b"\n", b"\r\n")).hexdigest(),
                                        "solo_compile": {k: j[k] for k in ("rc", "sources", "refs", "errors", "files_with_errors", "files_zero_error", "files_zero_error_zero_markers")},
                                        "solo_markers_total": sum(j["per_file_markers"].values())},
        "compiles_equivalently": j["errors"] == 12748 and j["files_with_errors"] == 110 and sum(j["per_file_markers"].values()) == 23255,
    }
    (OUT / "m1massage_fix_variants.json").write_text(json.dumps(rec, indent=1) + "\n", encoding="utf-8")
    print("saved", OUT / "m1massage_fix_variants.json")


if __name__ == "__main__":
    main()
