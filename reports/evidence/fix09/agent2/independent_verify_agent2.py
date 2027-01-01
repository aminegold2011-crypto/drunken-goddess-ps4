#!/usr/bin/env python3
"""Independent verification of fix09 pin/metadata/boot-logo claims (agent-2 helper).

Does not import tools/assets/check_movie_pins.py; recomputes everything from
scratch so a bug in the repo checker cannot hide a mismatch. Prints JSON.
"""
from __future__ import annotations

import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(sys.argv[1] if len(sys.argv) > 1 else ".")
errors: list[str] = []
checks = 0


def check(cond: bool, msg: str) -> None:
    global checks
    checks += 1
    if not cond:
        errors.append(msg)


def sha_file(rel: str) -> tuple[int, str]:
    raw = (ROOT / rel).read_bytes()
    return len(raw), hashlib.sha256(raw).hexdigest()


def pin(rel: str) -> dict:
    n, h = sha_file(rel)
    return {"path": rel, "bytes": n, "sha256": h}


out: dict = {"repo_root": str(ROOT.resolve()), "pins": {}}

# ---- 1. canonical file hashes -------------------------------------------------
CANON = {
    "analysis/video/prepared_movies_manifest.json": (292017, "370f53cf05afeefb445bff4fabfd66cf770543409b6f0aab2d7b152254cb3b8f"),
    "analysis/video/video_fragment.json": (58168, "b6801f6b473da8977bf0d850b4508d3d8fe31f9eb403a5292c948f507c223f6e"),
    "analysis/video/video_fragment_uniform720.json": (58168, "b6801f6b473da8977bf0d850b4508d3d8fe31f9eb403a5292c948f507c223f6e"),
    "analysis/config/config_fragment.json": (2993, "af8d1689d59af8ef4a7c9d955f0c138863e3d45219ae0236aa2e9bc1cb59ab3c"),
}
for rel, (n, h) in CANON.items():
    p = pin(rel)
    out["pins"][rel] = p
    check(p["bytes"] == n, f"{rel}: bytes {p['bytes']} != {n}")
    check(p["sha256"] == h, f"{rel}: sha256 {p['sha256']} != {h}")

# fragment files byte identical
check((ROOT / "analysis/video/video_fragment.json").read_bytes() ==
      (ROOT / "analysis/video/video_fragment_uniform720.json").read_bytes(),
      "video_fragment.json and video_fragment_uniform720.json differ")

# ---- 2. manifest structure + digest -------------------------------------------
raw_manifest = (ROOT / "analysis/video/prepared_movies_manifest.json").read_bytes()
check(b"\r\n" in raw_manifest and raw_manifest.count(b"\r\n") == raw_manifest.count(b"\n"),
      "manifest is not pure CRLF")
m = json.loads(raw_manifest.decode("utf-8"))
out["manifest_summary"] = {
    "schema": m.get("schema"), "policy": m.get("policy"),
    "videos": len(m.get("videos", [])), "summary": m.get("summary"),
    "crlf_lines": raw_manifest.count(b"\r\n"),
}
check(m.get("schema") == "dgps4.prepared-movies.v1", "manifest schema")
check(m.get("policy") == "uniform720", "manifest policy")
videos = m.get("videos", [])
check(len(videos) == 85, f"manifest videos {len(videos)} != 85")
check([v.get("index") for v in videos] == list(range(85)), "manifest indices not 0..84 contiguous")
check(all(v.get("action") == "transcode" for v in videos), "non-transcode action present")
summ = m.get("summary", {})
check(summ.get("escalated") == 0, "summary.escalated != 0")
in_bytes = sum((v.get("input") or {}).get("bytes", 0) for v in videos)
out_bytes = sum((v.get("output") or {}).get("bytes", 0) for v in videos)
in_n = sum((v.get("input") or {}).get("bytes", 0) for v in videos)  # same source
check(out_bytes == 118386369 and summ.get("output_bytes") == 118386369, "output bytes mismatch")
check(summ.get("input_bytes") == 484012981 and in_bytes == 484012981, "input bytes mismatch")
check(summ.get("inputs") == 85 and summ.get("outputs") == 85 and summ.get("passed") == 85 and summ.get("failed") == 0,
      "summary counts")
lines = []
for v in sorted(videos, key=lambda r: r["index"]):
    vo = v.get("output") or {}
    lines.append("{}\t{}\t{}\t{}\t{}\n".format(
        v["index"], v["action"], (v.get("input") or {}).get("sha256", ""),
        vo.get("sha256", ""), vo.get("bytes", 0)))
digest = hashlib.sha256("".join(lines).encode("utf-8")).hexdigest()
out["manifest_summary"]["recomputed_pack_digest"] = digest
check(digest == "a670e0887376326a3bc8139589a1eeeff7ec25889ed30a5a04a59cb0788feaaa", "recomputed pack digest")
check(summ.get("pack_digest_sha256") == digest, "summary.pack_digest_sha256 mismatch")
logo_rows = {}
for v in videos:
    i = v["index"]
    if i in (68, 69, 70):
        logo_rows[i] = {
            "input_sha256": (v.get("input") or {}).get("sha256"),
            "input_resolution": (v.get("input") or {}).get("resolution"),
            "output_relpath": v.get("output_relpath"),
            "output_app0_path": v.get("app0_path"),
            "category": v.get("category"),
            "input_meta": {k: (v.get("input") or {}).get(k) for k in ("width", "height", "profile", "level", "fps", "nb_frames", "duration", "bytes")},
            "output_bytes": (v.get("output") or {}).get("bytes"),
            "output_sha256": (v.get("output") or {}).get("sha256"),
            "out_meta": {k: (v.get("output") or {}).get(k) for k in ("width", "height", "profile", "level", "fps", "nb_frames", "duration", "has_ctts")},
        }
out["logos"] = logo_rows
exp_logos = {
    68: (20567661, "6badd1bab26d38f4eab30940a8072e08a762934caefb61b3c0c20e00cfbfce05"),
    69: (20693764, "a72717add20866128a0219047f292f5e34e5db8504f56dc6d4716647060aa974"),
    70: (20171956, "bf4044890a1fde39b86eb8e1f38105e112997eb3736e4539171bbbe66e0b600a"),
}
for i, (n, h) in exp_logos.items():
    chk = logo_rows.get(i, {})
    check(chk.get("output_bytes") == n and chk.get("output_sha256") == h, f"logo {i} output pin")
    check(chk.get("output_app0_path") == f"/app0/movies/movie_{i:02d}.mp4", f"logo {i} app0 path")
    check(chk.get("output_relpath") == f"movies/movie_{i:02d}.mp4", f"logo {i} relpath")

# ---- 3. fragments match manifest ---------------------------------------------
frag = json.loads((ROOT / "analysis/video/video_fragment_uniform720.json").read_text(encoding="utf-8"))
entries = frag.get("entries", [])
check(len(entries) == 85, f"fragment entries {len(entries)} != 85")
by_path = {e.get("path"): e for e in entries}
for v in videos:
    i = v["index"]
    p = f"video/movie_{i:02d}.mp4"
    e = by_path.get(p)
    check(e is not None, f"fragment missing {p}")
    if not e:
        continue
    vo = v.get("output") or {}
    check(e.get("sha256") == vo.get("sha256"), f"fragment sha {p}")
    check(e.get("raw_size") == vo.get("bytes"), f"fragment size {p}")
    check(e.get("storage") == "loose" and e.get("source") == f"movies/movie_{i:02d}.mp4", f"fragment storage/source {p}")
    em = e.get("meta") or {}
    check(em.get("width") == 1280 and em.get("height") == 720 and em.get("video_codec") == "h264" and em.get("container") == "mp4",
          f"fragment meta {p}: {em}")
    check(em.get("duration_ms") == round(float(vo.get("duration", 0)) * 1000), f"fragment duration {p}")
check("no /app0/assets/video duplicate" in frag.get("notes", ""), "fragment notes single-layout")

# ---- 4. bundle metadata fragment records + artifacts -------------------------
bl = json.loads((ROOT / "analysis/bundle/bundle_lock.json").read_text(encoding="utf-8"))
frag_records = bl.get("fragments") or []
out["bundle_lock_fragments"] = {}
for rec in frag_records:
    rel = rec.get("fragment") or rec.get("path")
    if not rel:
        continue
    p = pin(rel)
    out["bundle_lock_fragments"][rec.get("id")] = {"claim": [rec.get("bytes"), rec.get("sha256")], "actual": [p["bytes"], p["sha256"]]}
    check(rec.get("bytes") == p["bytes"], f"bundle_lock {rec.get('id')} bytes {rec.get('bytes')} != {p['bytes']}")
    check(rec.get("sha256") == p["sha256"], f"bundle_lock {rec.get('id')} sha mismatch")
check(len(frag_records) == 11, f"bundle_lock fragment count {len(frag_records)}")

br = json.loads((ROOT / "analysis/bundle/bundle_report.json").read_text(encoding="utf-8"))
bud = json.loads((ROOT / "analysis/bundle/budget_report.json").read_text(encoding="utf-8"))
for label, doc in (("bundle_report", br), ("budget_report", bud)):
    recs = doc.get("fragments") or []
    check(len(recs) == 11, f"{label} fragment count {len(recs)}")
    for rec in recs:
        rel = rec.get("fragment") or rec.get("path")
        if not rel or not (ROOT / rel).is_file():
            continue
        n, h = sha_file(rel)
        check(rec.get("fragment_bytes", rec.get("bytes")) == n, f"{label} {rec.get('id')} bytes")
        check(rec.get("fragment_sha256", rec.get("sha256")) == h, f"{label} {rec.get('id')} sha")

# artifacts declared in bundle_report
art_checked = 0
art_mismatch = []
for a in br.get("artifacts", []):
    rel = a.get("path", "")
    fp = ROOT / "analysis/bundle" / rel
    if fp.is_file():
        n, h = sha_file("analysis/bundle/" + rel)
        art_checked += 1
        if a.get("bytes") != n or a.get("sha256") != h:
            art_mismatch.append({"path": rel, "claim": [a.get("bytes"), a.get("sha256")], "actual": [n, h]})
check(not art_mismatch, f"bundle_report local artifacts mismatch: {art_mismatch}")
check(br.get("artifacts") == br.get("verification", {}).get("determinism", {}).get("artifacts"),
      "bundle_report artifacts != determinism.artifacts")
out["bundle_report_local_artifacts"] = {"checked": art_checked, "mismatches": art_mismatch,
                                        "total_artifacts": len(br.get("artifacts", []))}

# package_full REFERENCE_SHA256
pf = (ROOT / "scripts/ps4/package_full.py").read_text(encoding="utf-8")
import ast
consts = {}
for node in ast.parse(pf).body:
    if isinstance(node, ast.Assign):
        for tgt in node.targets:
            if isinstance(tgt, ast.Name) and tgt.id in ("REFERENCE_SHA256", "REFERENCE_TOTAL_BYTES", "REFERENCE_PACK_COUNT", "REFERENCE_ENTRY_COUNT", "REFERENCE_LOOSE_COUNT"):
                try:
                    consts[tgt.id] = ast.literal_eval(node.value)
                except Exception:
                    pass
out["package_full_constants"] = consts
for name, h in (consts.get("REFERENCE_SHA256") or {}).items():
    n, ah = sha_file("analysis/bundle/" + name)
    check(ah == h, f"package_full REFERENCE_SHA256[{name}] {h[:16]} != {ah[:16]}")
check(consts.get("REFERENCE_TOTAL_BYTES") == 2543275823, "REFERENCE_TOTAL_BYTES")
check(consts.get("REFERENCE_PACK_COUNT") == 10, "REFERENCE_PACK_COUNT")
check(consts.get("REFERENCE_ENTRY_COUNT") == 2633, "REFERENCE_ENTRY_COUNT")
check(consts.get("REFERENCE_LOOSE_COUNT") == 85, "REFERENCE_LOOSE_COUNT")

# budget arithmetic
tot = bud.get("totals") or {}
check(tot.get("total_bytes") == 2543275823, f"budget total_bytes {tot.get('total_bytes')}")
check(tot.get("headroom_bytes") == 141078737, f"budget headroom {tot.get('headroom_bytes')}")
check(tot.get("pack_bytes") == 2424889454 and tot.get("loose_bytes") == 118386369 and
      tot.get("entries_total") == 2633 and tot.get("entries_packed") == 2548 and tot.get("entries_loose") == 85 and
      tot.get("packs") == 10 and tot.get("budget_bytes") == 2684354560 and tot.get("budget_compliant") is True,
      f"budget pack/loose totals {tot}")
out["budget_totals"] = tot

# release_gaps artifacts
rg = json.loads((ROOT / "analysis/release_gaps.json").read_text(encoding="utf-8"))
rg_bad = []
rg_n = 0
for a in rg.get("artifacts", []):
    rel = a.get("path", "")
    if rel.startswith("analysis/") and (ROOT / rel).is_file():
        n, h = sha_file(rel)
        rg_n += 1
        if a.get("bytes") != n or a.get("sha256") != h:
            rg_bad.append({"path": rel, "claim": [a.get("bytes"), a.get("sha256")], "actual": [n, h]})
out["release_gaps_artifacts"] = {"checked": rg_n, "mismatches": rg_bad}
check(not rg_bad, f"release_gaps artifacts mismatch {rg_bad}")
av = (rg.get("bundle_snapshot") or {}).get("action_variant") or {}
check(av.get("raw_video_bytes") == 118386369 and av.get("projected_total_bytes") == 2543275823 and
      av.get("over_budget_bytes") == -141078737, f"release_gaps action_variant {av}")
out["release_gaps_action_variant"] = av

# docs RELEASE_GAPS artifact rows
rgm = (ROOT / "docs/RELEASE_GAPS.md").read_text(encoding="utf-8")
for rel, want in (("analysis/bundle/bundle_lock.json", "796a2fa3856ea90a7df7178b2115a72933250ac849410f2abd43b53d99540246"),
                  ("analysis/bundle/budget_report.json", "efc2de94094a03ab7fb9c25e8ae59cdc99faa1e1b4b7fbf1b637b445ffca6d1c")):
    check(want in rgm, f"RELEASE_GAPS.md missing refreshed pin for {rel}")

# ---- 5. stale tokens in active files (fresh regex, independent) ---------------
STALE = [
    "1df0c14414401366c59c44a4c5a43f14fa69e60f9571ebc88e2050af2dea7fab",
    "0ad3fad8a731d331870ed1767a65951b3fc2c88a9c6440ac1854c9df4f1b918d",
    "7feb5f9410ec2d4902cef6bd00dc90c6f490ec56715912bfe8fc6ad6540f3f32",
    "b1655f489a84e6f487a9ac3ec8bd10e785208531e45eeff5046c1542a435d60b",
    "21a572d85ce42754ca03328aee855e018250392806a11a723e7b18469e4a64a5",
    "b520d69ac1b4f4e622a8611daf8829f16a5b446d0407f7e60cc3a0fb17ef5701",
    "1d54afa8cd36f13a70783ec2f3b2e612288c587d2279a54f110a5d321525e2f0",
    "079315377c7abcca139fb5e1a7700f047e9185d3baa7badc65d25bba9be1ca71",
]
ACTIVE = [
    "analysis/bundle/README.md", "analysis/bundle/budget_report.json", "analysis/bundle/budget_report.md",
    "analysis/bundle/bundle_lock.json", "analysis/bundle/bundle_report.json", "analysis/release_gaps.json",
    "docs/RELEASE_GAPS.md", "docs/architecture/video_runtime.md", "docs/ps4/asset_pipeline.md",
    "docs/ps4/bundle_build.md", "scripts/ps4/package_full.py", "analysis/video/video_fragment.json",
    "analysis/video/video_fragment_uniform720.json",
]
stale_hits = []
for rel in ACTIVE:
    txt = (ROOT / rel).read_text(encoding="utf-8", errors="replace")
    for tok in STALE:
        if tok in txt:
            idx = txt.find(tok)
            stale_hits.append({"file": rel, "token": tok[:16], "context": txt[max(0, idx - 40):idx + len(tok) + 20].replace("\n", " ")})
    for numtok in ("165744", "165,744", "60170", "60,170", "376766973", "376,766,973", "2801656427", "2,801,656,427", "117301867", "117,301,867"):
        if re.search(r"[0-9A-Fa-f]" + re.escape(numtok) + r"[0-9A-Fa-f]", txt) is None and numtok in txt:
            stale_hits.append({"file": rel, "token": numtok, "context": "numeric stale token"})
out["stale_token_hits_active_files"] = stale_hits
check(not stale_hits, f"stale tokens in active files: {stale_hits[:5]}")

# ---- 6. boot logo rule matrix (original GetLocalizedLogoMovie semantics) ------
sys.path.insert(0, str(ROOT / "tools/assets"))
import compile_config_data as ccd  # noqa: E402
matrix = {
    "en": "EN", "en-US": "EN", "fr": "EN", "de": "EN", "zh-Hant": "EN", "zh-TW": "EN",
    "zh": "EN", "jp": "EN", "ko": "EN", "zh-CN-x": "EN", "xja": "EN",
    "ja": "JP", "ja-JP": "JP", "JA-jp": "JP", "ja_JP": "JP",
    "zh-Hans": "SC", "zh-Hans-CN": "SC", "ZH-HANS": "SC",
    "zh-CN": "SC", "zh-cn": "SC", "zh-SG": "SC", "zh-sg": "SC",
}
logo_matrix = {}
for code, want in matrix.items():
    got = ccd._logo_variant_for_language(code)
    logo_matrix[code] = {"got": got, "want": want}
    check(got == want, f"logo rule {code!r} -> {got} != {want}")
bc = json.loads((ROOT / "data/config/boot_config.json").read_text(encoding="utf-8"))
table = bc.get("logo_variant_for_language") or {}
check(len(table) == 15, f"boot_config logo_variant_for_language count {len(table)}")
check(table.get("ja") == "JP" and table.get("zh-Hans") == "SC" and table.get("zh-Hant") == "EN" and
      table.get("en") == "EN" and all(v == "EN" for k, v in table.items() if k not in ("ja", "zh-Hans")),
      f"boot_config table mismatch: {table}")
check(bc.get("logo_movies", {}).get("EN") == "Movie/Logo/T_PRERENDER_OP_EN.mp4" and
      bc.get("logo_movies", {}).get("JP") == "Movie/Logo/T_PRERENDER_OP_JP.mp4" and
      bc.get("logo_movies", {}).get("SC") == "Movie/Logo/T_PRERENDER_OP_SC.mp4", "boot_config logo_movies")
out["logo_rule_matrix"] = logo_matrix
out["boot_config_logo_variant_for_language"] = table
out["checks"] = checks
out["errors"] = errors
out["ok"] = not errors
print(json.dumps(out, indent=2, sort_keys=True))
sys.exit(0 if not errors else 1)
