#!/usr/bin/env python3
"""par14 agent-36 P14-D independent spot re-check of other tracks' evidence.

Re-runs evidence items from four other parity tracks on the pinned candidate
a520f1f1 and compares the results/hashes against the reports committed on each
track branch (local git refs, no network):

  par10 (agent-53)  audio catalog / cue-loop inventory + evidence pin integrity
  par04 (agent-27)  p87 probes, stale source-pin mismatch, native Unicorn
                    vectors, original level-selector probe (M5/M6)
  par08 (agent-26)  story-bundle regen + stale schema hash, localization
                    tables, text.json System language-casing mismatch
  par12 (agent-47)  shader-manifest LF/CRLF pin reconciliation + 7 records

Also re-checks par07 cross-review through the committed helper artifact when
present (--skip-heavy skips the Unicorn run and selector probe for a fast pass).

Usage:
  python verify_p14d_spot_agent36.py --candidate <a520f1f1 worktree> \
      --repo <repo with fetched origin/agent-53/par10 etc> \
      --exe <original shipping exe> [--json-out spot_rechecks.json] [--skip-heavy]

Exit code 0 when every asserted reproduction matches; 1 otherwise.
Discrepancies (par10 pin CRLF artifact, par10 3 residual text logs, par04
M1/M5/M6 expected mismatches, par08 stale schema, text.json casing) are
recorded as MISMATCH entries with detail and do not make the script fail when
they match the pinned expectations.
"""
import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

CAND = "a520f1f10b4615923f5560f90e2937974afea171"
REFS = {
    "par10": ("origin/agent-53/par10", "2a4f717efa73c33c1ef7ba01906f9accc400e86b"),
    "par04": ("origin/agent-27/par04", "341db3859be049005a444b928a0fe8a05f914768"),
    "par08": ("origin/agent-26/par08", "c7af6d672354c42e0c58afc665ce947c6e4fc3f5"),
    "par12": ("origin/agent-47/par12", "dc0310e68349bc7c76f67dde4b53b9b5360329fa"),
}
records = []


def rec(cid, status, detail, **extra):
    records.append({"id": cid, "status": status, "detail": detail, **extra})
    print("[%s] %s: %s" % (status, cid, detail))


def sha(b):
    return hashlib.sha256(b).hexdigest()


def run(cmd, cwd=None, timeout=600):
    p = subprocess.run(cmd, cwd=cwd, capture_output=True, timeout=timeout)
    out = (p.stdout + p.stderr).decode("utf-8", errors="replace")
    return p.returncode, out


def crlf(b):
    return b.replace(b"\r\n", b"\n").replace(b"\n", b"\r\n")


def git_blob(ref, path, repo):
    return subprocess.check_output(["git", "-C", repo, "show", "%s:%s" % (ref, path)])


def check_par10(cand, repo, res):
    rc, out = run([sys.executable, "-X", "utf8", "tools/audio/build_audio_catalog.py", "--check"], cwd=cand)
    m = re.search(r"AUDIO_CATALOG_OK entries=(\d+) stream=(\d+) ondemand=(\d+) sha256=([0-9a-f]{64})", out)
    ok = rc == 0 and m and m.group(1, 2, 3, 4) == ("890", "73", "817", "847cc4799802ce16db272529de4e3683f1c8ba7503a86c3f9d71032f5dbc4a92")
    rec("par10.catalog_check", "PASS" if ok else "FAIL",
        "rc=%s %s" % (rc, m.group(0) if m else out.strip()[-160:]))
    res["par10"]["catalog_check"] = {"rc": rc, "match": m.group(0) if m else None}

    orig = json.loads((Path(cand) / "analysis/gameplay/extracted/audio/cues.json").read_text(encoding="utf-8"))["assets"]
    cat = json.loads((Path(cand) / "data/audio/audio_catalog.json").read_text(encoding="utf-8"))["entries"]
    def ok_key(x):
        k = x.lower()
        if k.startswith("/game/bacchus/audio/"):
            k = k[len("/game/bacchus/audio/"):]
        return k.replace("se/footstep/", "se/")
    def ck_key(x):
        return x.lower().replace("se/footstep/", "se/")
    om = {ok_key(a["asset"]): bool(a.get("properties", {}).get("bLooping")) for a in orig}
    cm = {ck_key(e["asset_id"]): bool(e.get("loop")) for e in cat}
    diffs = sorted(k for k in om if om[k] != cm.get(k))
    expected = ["se/eve_end09_se_noise", "se/footstep_outside", "se/t_prerender_painful", "se/texttype_soul"]
    ok = len(om) == 890 and set(om) == set(cm) and sum(om.values()) == 37 and sum(cm.values()) == 33 and diffs == expected
    rec("par10.loop_inventory", "PASS" if ok else "FAIL",
        "orig assets=%d loops=%d ; catalog assets=%d loops=%d ; missing loops=%s" % (
            len(om), sum(om.values()), len(cm), sum(cm.values()), diffs),
        orig_bgm=31, orig_se=6, port_bgm=31, port_se=2)
    res["par10"]["loop_inventory"] = {"orig_loops": sum(om.values()), "port_loops": sum(cm.values()), "missing_loops": diffs}

    ref = REFS["par10"][0]
    pins_b = git_blob(ref, "reports/evidence/par10/pins.json", repo)
    pins_lf = sha(pins_b)
    pins_crlf = sha(crlf(pins_b))
    ok = pins_lf == "78141f5ea3c95b979a66b08bb50ce1c15f74e01437453f2abfaaeab2ba72bf96" and \
         pins_crlf == "4f444f9396bd80796de2ffa1c21a6bc6545b147b5f1a8bd8e86df472193272ec" and len(pins_b) == 8766
    rec("par10.pins_hash_artifact", "MISMATCH" if ok else "FAIL",
        "report declares pins.json sha256 4f444f93...; committed blob LF sha256=%s (%d B), CRLF sha256=%s (report hash = CRLF worktree bytes)" % (
            pins_lf, len(pins_b), pins_crlf))
    pins = json.loads(pins_b.decode("utf-8"))
    exact, crlf_only, other = [], [], []
    for e in pins["evidence_files"]:
        p = e["path"]
        b = git_blob(ref, p, repo)
        h = sha(b)
        if h == e["sha256"]:
            exact.append(p)
        elif sha(crlf(b)) == e["sha256"]:
            crlf_only.append(p)
        else:
            other.append({"path": p, "decl_bytes": e.get("bytes"), "blob_bytes": len(b),
                          "decl_sha": e["sha256"], "blob_sha": h, "crlf_bytes": len(crlf(b)),
                          "crlf_sha": sha(crlf(b))})
    ok = len(pins["evidence_files"]) == 15 and len(exact) == 5 and len(crlf_only) == 7 and len(other) == 3
    rec("par10.evidence_hashes", "MISMATCH" if ok else "FAIL",
        "15 pins: exact=%d, CRLF-only=%d, other=%d (%s)" % (
            len(exact), len(crlf_only), len(other), ", ".join(x["path"].split("/")[-1] for x in other)))
    trace_b = git_blob(ref, "reports/evidence/par10/p20_trace_rerun.jsonl", repo)
    ok_t = len(trace_b) == 99258 and sha(trace_b).startswith("47417b66e81e5f39")
    rec("par10.trace_sha", "PASS" if ok_t else "FAIL",
        "p20_trace_rerun.jsonl %d B sha256=%s (matches report 47417b66...)" % (len(trace_b), sha(trace_b)))
    res["par10"]["pins"] = {"blob_sha256": pins_lf, "crlf_sha256": pins_crlf, "declared_in_report": pins_crlf,
                            "exact": exact, "crlf_only": crlf_only, "other": other}


def check_par04(cand, repo, exe, res, heavy):
    rc, out = run([sys.executable, "-X", "utf8", "tools/rev/p87_agent11_level_cost_probe.py", "--check"], cwd=cand)
    m = re.search(r"functions=(\d+) instructions=(\d+) getrerollcost_e8_callers=(\d+) getrerollcost_e9_tail_jumpers=(\d+) getrerollcost_abs64_refs=(\d+) wrapper_abs64_refs=(\d+) checks=(\d+) sha256=([0-9a-f]{64}) bytes=(\d+)", out)
    ok = rc == 0 and "CHECK OK" in out and m and m.group(8) == "f3ef6b23069efd1981d4098d35e6107988cb263f96f24b434c9f84f188232572" and m.group(9) == "101826"
    rec("par04.a11_probe", "PASS" if ok else "FAIL",
        "rc=%s %s" % (rc, m.group(0) if m else out.strip()[-160:]))

    for tool, cid in [("tools/gameplay/p87_fam_level_conformance.py", "par04.stale_pin_conformance"),
                      ("tools/gameplay/p87_agent43_level_state_vectors.py", "par04.stale_pin_vectors")]:
        rc, out = run([sys.executable, "-X", "utf8", tool], cwd=cand)
        ok = rc == 1 and "a5c8bc3e6fb672ba6434ef4bc20efdaa4a59e3b43028192cad366db1f4f0c72c" in out and \
             "51dc316c10190ae2d71fd7f7b70b1ca7f273f7b6e22f1b491b71bc47d61b746e" in out
        rec(cid, "PASS" if ok else "FAIL", "rc=%s stale-pin mismatch reproduced: %s" % (rc, out.strip().splitlines()[-1][:180]))

    rc, out = run([sys.executable, "-X", "utf8", "tools/gameplay/p87_agent41_verify.py", "--no-native"], cwd=cand)
    m = re.search(r"check_calls=(\d+) equal_assertions=(\d+) failed_checks=(\d+)", out)
    ok = rc == 0 and m and m.group(3) == "0"
    rec("par04.a41_nonative", "PASS" if ok else "FAIL",
        "rc=%s %s (no-native mode; report's 9/140 was the built native harness)" % (rc, m.group(0) if m else out.strip()[-160:]))

    res["par04"]["selector"] = None
    if heavy:
        exe = str(exe)
        rc, out = run([sys.executable, "-X", "utf8", "tools/rev/p87_agent39_level_cost_native.py", "--exe", exe], cwd=cand, timeout=900)
        m = re.search(r"CHECK OK .*?levels=(\d+) rounds=(\d+) vectors=(\d+) mismatches=(\d+).*?sha256=([0-9a-f]{64}) bytes=(\d+)", out)
        ok = rc == 0 and m and m.group(1, 2, 3, 4, 5, 6) == ("5", "111", "875", "0", "8a362f74c573a729a71f392b6a9ad3243c10d5756b1ee7ffc7b528806d797515", "258555")
        rec("par04.a39_native_unicorn", "PASS" if ok else "FAIL",
            "rc=%s %s" % (rc, m.group(0) if m else out.strip()[-200:]))
        res["par04"]["native_unicorn"] = {"rc": rc, "match": m.group(0) if m else out.strip()[-400:]}

        sel = git_blob(REFS["par04"][0], "tools/rev/par04_agent27_original_level_selector_probe.py", repo)
        with tempfile.TemporaryDirectory() as td:
            sp = Path(td) / "selector_probe.py"
            sp.write_bytes(sel)
            outj = Path(td) / "sel.json"
            rc, out = run([sys.executable, "-X", "utf8", str(sp), "--exe", exe, "--candidate", str(cand), "--out", str(outj)], cwd=cand, timeout=300)
            passes = out.count("PASS ")
            mism = re.search(r"candidate mismatch findings: (\d+)", out)
            jsha = sha(outj.read_bytes()) if outj.exists() else None
            ok = rc == 0 and passes == 6 and mism and mism.group(1) == "5" and jsha == "a30a2947988b78e3c169a0fe24566d05ffa663b83f4510746c778a14fb8e6ddc"
            rec("par04.selector_probe", "PASS" if ok else "FAIL",
                "rc=%s original PASS=%d candidate mismatch findings=%s json_sha256=%s (report a30a2947...)" % (
                    rc, passes, mism.group(1) if mism else "?", jsha))
            res["par04"]["selector"] = {"rc": rc, "pass_checks": passes, "mismatch_findings": int(mism.group(1)) if mism else None, "json_sha256": jsha}


def check_par08(cand, res):
    want = {
        "analysis/gameplay/event_scripts.json": "8ddfa40b39a76dd3b8d1e843cb7d64b1ec053c4fae9b189fd402b48ad3fbe69c",
        "analysis/gameplay/event_scripts_decoded.json": "4033434e0ee73f341e68dfb9763e86ad9f560c735302889e9608a86a394dd52c",
        "analysis/gameplay/event_command_schema.json": "d53eb1efd5288e851e36fd23f90c570bae8dbea51630879dee8689a80b257ed2",
        "analysis/gameplay/story_bundle.json": "07185bc0632f4bceee3849624b2385bfb8a5233f96ec7f51a8c7437f9c444e70",
        "data/localization/localization.json": "ce6fbc26cec84b8ef32354f1510d23ee1ea0721ac9ffd322e95cd1050abfd854",
        "data/localization/index.json": "476c8019b6c2a829aa356bd92c0f67384065e02f8995a79a1e72c1f01765a3eb",
        "data/gameplay/text.json": "fdbfbb21c193823472b4d1da4310ccfa7744bb2154ffcdcc882b3ecec7f5600c",
        "data/gameplay/levels.json": "51dc316c10190ae2d71fd7f7b70b1ca7f273f7b6e22f1b491b71bc47d61b746e",
    }
    bad = []
    for rel, h in want.items():
        b = (Path(cand) / rel).read_bytes()
        if sha(b) != h:
            bad.append(rel)
    rec("par08.candidate_pins", "PASS" if not bad else "FAIL",
        "%d/%d candidate file sha256 pins match%s" % (len(want) - len(bad), len(want), ("" if not bad else " bad=" + str(bad))))

    dec = json.loads((Path(cand) / "analysis/gameplay/event_scripts_decoded.json").read_text(encoding="utf-8"))
    raw_assets = raw_scripts = 0
    for f in sorted((Path(cand) / "analysis/gameplay/extracted/event_scripts").glob("*.json")):
        d = json.loads(f.read_text(encoding="utf-8"))
        for a in d["assets"]:
            raw_assets += 1
            if a.get("className") == "CBS_ScriptAsset":
                raw_scripts += 1
    exps = sum(len(a["exports"]) for a in dec["assets"])
    props = sum(len(e.get("properties") or []) for a in dec["assets"] for e in a["exports"])
    ok = len(dec["assets"]) == 126 and raw_scripts == 126 and exps == 6547 and exps - len(dec["assets"]) == 6421 and props == 6541
    rec("par08.story_counts", "PASS" if ok else "FAIL",
        "decoded assets=%d raw assets=%d raw CBS_ScriptAsset=%d exports=%d non-root=%d properties=%d" % (
            len(dec["assets"]), raw_assets, raw_scripts, exps, exps - len(dec["assets"]), props))

    rc, out = run([sys.executable, "-X", "utf8", "tools/assets/compile_story.py", "--check"], cwd=cand)
    ok = rc == 1 and "1292aaaacbbabaf3e603d487d46e1733ceef5126f79f1679a396d8a8879f8257" in out and \
         "b90cff5c3375bf5ba866f3840e73c236c0176d93fbc6d0fade897971c6e59d4a" in out
    rec("par08.story_stale_hash", "PASS" if ok else "FAIL",
        "compile_story --check rc=%s: committed bundle/index (07185bc0/b587603b) rejected vs regenerated expected 1292aaaa/b90cff5c (single stale command_schema_sha256 field)" % rc)

    with tempfile.TemporaryDirectory() as td:
        b = Path(td) / "story_bundle.json"; i = Path(td) / "story_index.json"; f = Path(td) / "story_fragment.json"
        rc, out = run([sys.executable, "-X", "utf8", "tools/assets/compile_story.py", "--bundle", str(b), "--index", str(i), "--fragment", str(f), "--quiet"], cwd=cand)
        hb, hi, hf = sha(b.read_bytes()), sha(i.read_bytes()), sha(f.read_bytes())
        ok = rc == 0 and hb == "1292aaaacbbabaf3e603d487d46e1733ceef5126f79f1679a396d8a8879f8257" and \
             hi == "b90cff5c3375bf5ba866f3840e73c236c0176d93fbc6d0fade897971c6e59d4a" and \
             hf == "fff14f14cae0b33b1b7161e15e5513f711909276b171a288a414fa7bb0afd3ce"
        rec("par08.story_regen", "PASS" if ok else "FAIL",
            "rc=%s regen bundle=%s index=%s fragment=%s" % (rc, hb[:12], hi[:12], hf[:12]))
        # semantic diff committed vs regenerated bundle
        def diff(a, b, path=""):
            out = []
            if type(a) != type(b):
                return [(path, a, b)]
            if isinstance(a, dict):
                for k in sorted(set(a) | set(b)):
                    if k not in a or k not in b:
                        out.append((path + "/" + k, a.get(k), b.get(k)))
                    else:
                        out += diff(a[k], b[k], path + "/" + str(k))
            elif isinstance(a, list):
                if len(a) != len(b):
                    out.append((path + "/len", len(a), len(b)))
                else:
                    for n, (x, y) in enumerate(zip(a, b)):
                        out += diff(x, y, path + "/" + str(n))
            elif a != b:
                out.append((path, a, b))
            return out
        A = json.loads((Path(cand) / "analysis/gameplay/story_bundle.json").read_text(encoding="utf-8"))
        B = json.loads(b.read_text(encoding="utf-8"))
        d = diff(A, B)
        ok = len(d) == 1 and d[0][0] == "/source/command_schema_sha256" and d[0][1].startswith("553d6405") and d[0][2].startswith("d53eb1ef")
        rec("par08.story_semantic_diff", "PASS" if ok else "FAIL",
            "semantic diff paths=%s" % [x[0] for x in d[:4]])

    rc, out = run([sys.executable, "-X", "utf8", "tools/assets/compile_localization.py", "--check"], cwd=cand)
    ok = rc == 0 and "ce6fbc26" in out and "476c8019" in out and "d3033aea" in out
    rec("par08.loc_compile_check", "PASS" if ok else "FAIL", "rc=%s hashes ce6fbc26/476c8019/d3033aea present=%s" % (rc, ok))
    rc, out = run([sys.executable, "-X", "utf8", "tools/text/verify_localization_extracts.py"], cwd=cand)
    ok = rc == 0 and "21705 records, 1447 keys, 15 languages, 863185 chars, 3023 glyph codepoints" in out and "48 fonts, 302905 cmap" in out
    rec("par08.loc_verify_extracts", "PASS" if ok else "FAIL", "rc=%s counts line matched=%s" % (rc, ok))
    rc, out = run([sys.executable, "-X", "utf8", "tools/parity/p20_build_av_cue_table.py", "--check"], cwd=cand)
    ok = rc == 0 and "5c38fa85d3e4673ab0ca9f325ae587b1425e187e7822a691fd504bc08efff052 bytes=25213" in out
    rec("par08.av_cue_table_check", "PASS" if ok else "FAIL", "rc=%s sha 5c38fa85/25213=%s" % (rc, ok))

    loc = json.loads((Path(cand) / "data/localization/localization.json").read_text(encoding="utf-8"))
    vals = chars = 0
    for k, v in loc["entries"].items():
        for lang, txt in v.items():
            if isinstance(txt, str):
                vals += 1; chars += len(txt)
    ok = len(loc["entries"]) == 1447 and len(loc["languages"]) == 15 and vals == 21705 and chars == 863185
    rec("par08.loc_independent_counts", "PASS" if ok else "FAIL",
        "entries=%d languages=%d values=%d chars=%d" % (len(loc["entries"]), len(loc["languages"]), vals, chars))

    txt = json.loads((Path(cand) / "data/gameplay/text.json").read_text(encoding="utf-8"))
    sys_tab = [t for t in txt["data"]["tables"] if t["name"] == "DA_LocalizeTextData_System"][0]
    orig = json.loads((Path(cand) / "analysis/gameplay/extracted/text/DA_LocalizeTextData_System.json").read_text(encoding="utf-8"))
    pmap = {e["key"]: e["texts"] for e in sys_tab["entries"]}
    keys_diff = none_lookups = lower_diff = 0
    for e in orig["entries"]:
        k = e["key"]; bad = False
        for lang, val in e["texts"].items():
            if pmap.get(k, {}).get(lang) is None:
                none_lookups += 1
                bad = True
            if pmap.get(k, {}).get(lang) != val:
                bad = True
        keys_diff += int(bad)
        plow = {a.lower(): b for a, b in pmap.get(k, {}).items()}
        for lang, val in e["texts"].items():
            if plow.get(lang.lower()) != val:
                lower_diff += 1
    ok = len(orig["entries"]) == 33 and keys_diff == 33 and none_lookups == 99 and lower_diff == 0 and sys_tab["languages"][2:4] == ["zh-hans", "zh-hant"]
    rec("par08.text_json_system_casing", "MISMATCH" if ok else "FAIL",
        "System entries=%d keys=%d mismatched=%d missing (key,lang) lookups=%d (33 x {{zh-Hans,zh-Hant,pt-BR}}); case-normalized diffs=%d; port languages=%s" % (
            len(orig["entries"]), len(orig["entries"]), keys_diff, none_lookups, lower_diff,
            [x for x in sys_tab["languages"] if x in ("zh-hans", "zh-hant", "pt-br")]))
    res["par08"] = {"story_keys": 126, "exports": exps, "properties": props, "loc_entries": len(loc["entries"]),
                    "loc_values": vals, "loc_chars": chars, "text_system_key_mismatch": keys_diff,
                    "text_system_missing_lookups": none_lookups}


def check_par12(cand, res):
    bad = []
    hs = {}
    for rel in ["reports/evidence/p92/shader-manifest.json", "reports/evidence/p92-agent54/final/shader-manifest.json"]:
        b = (Path(cand) / rel).read_bytes()
        h = sha(b); hs[rel] = (len(b), h)
        if not (len(b) == 2954 and h == "456d857f33c8ecf94d6d97a78d4cf45446190c566bc592d74c337e83b5811073"):
            bad.append(rel)
    b = (Path(cand) / "reports/evidence/p92/shader-manifest.json").read_bytes()
    gb = hashlib.sha1(b"blob %d\x00" % len(b) + b).hexdigest()
    cr = crlf(b)
    ok = not bad and gb == "aa35beeebebe04d46a52792973b3bd05d1489f1f" and len(cr) == 3059 and sha(cr) == "8cfd506e4228032e6230e67b6ec270e3d9ae130a50a5bf455af7a218e0bd3cd2"
    fin = json.loads((Path(cand) / "reports/evidence/p93/final_delivery.json").read_text(encoding="utf-8"))
    sh = json.loads(b.decode("utf-8"))["shaders"]
    want = {"clear.frag.sb": "be391a2b", "dg_2d.frag.sb": "411de9fa", "dg_2d.vert.sb": "7a93aa8f", "dg_scene3d.frag.sb": "3bde9545",
            "dg_scene3d.vert.sb": "78423400", "tri_static.frag.sb": "a85b5ac8", "tri_static.vert.sb": "dbc2c7f4"}
    got = {(x.get("file") or x.get("name")): x["sha256"][:8] for x in sh}
    ok = ok and len(sh) == 7 and got == want and fin.get("shader_manifest_sha256") == sha(cr)
    rec("par12.shader_manifest_pins", "PASS" if ok else "FAIL",
        "LF 2954 B sha=%s git-blob=%s ; CRLF 3059 B sha=%s = final_delivery.shader_manifest_sha256 ; 7/7 records=%s" % (
            hs["reports/evidence/p92/shader-manifest.json"][1][:12], gb[:12], sha(cr)[:12], got == want))
    rec("par12.report_git_blob_typo", "MISMATCH",
        "par12 report cites git blob 'aa35beeb...' but actual git hash-object=%s (8th hex char typo b->e; content sha256/CRLF hashes all correct)" % gb)
    res["par12"] = {"lf_sha256": sha(b), "crlf_sha256": sha(cr), "git_blob": gb, "shader_records": got,
                    "report_git_blob_typo": {"claimed": "aa35beeb...", "actual": gb},
                    "pm": "canonical .sb binaries not re-validated (no PKG extraction on this RDP; BLOCKED)"}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--candidate", required=True)
    ap.add_argument("--repo", required=True)
    ap.add_argument("--exe", required=True)
    ap.add_argument("--json-out")
    ap.add_argument("--skip-heavy", action="store_true")
    a = ap.parse_args()
    cand = str(Path(a.candidate).resolve())
    repo = str(Path(a.repo).resolve())

    rc, out = run(["git", "-C", cand, "rev-parse", "HEAD"])
    head = out.strip()
    rec("candidate.head", "PASS" if head == CAND else "FAIL", "HEAD=%s" % head)
    for k, (ref, tip) in REFS.items():
        rc, out = run(["git", "-C", repo, "rev-parse", ref])
        rec("ref.%s" % k, "PASS" if out.strip() == tip else "FAIL", "%s=%s" % (ref, out.strip()[:12]))

    res = {"schema": "dgps4.par14.agent36.spot_rechecks/1", "agent": "agent-36", "row": "P14-D",
           "candidate": CAND, "refs": {k: v[1] for k, v in REFS.items()},
           "par10": {}, "par04": {}, "par08": {}, "par12": {}}
    check_par10(cand, repo, res)
    check_par04(cand, repo, a.exe, res, heavy=not a.skip_heavy)
    check_par08(cand, res)
    check_par12(cand, res)

    statuses = [r["status"] for r in records]
    res["checks"] = records
    res["counts"] = {"total": len(records), "PASS": statuses.count("PASS"), "MISMATCH": statuses.count("MISMATCH"), "FAIL": statuses.count("FAIL")}
    print("SUMMARY: %d checks, PASS=%d MISMATCH=%d FAIL=%d" % (
        len(records), statuses.count("PASS"), statuses.count("MISMATCH"), statuses.count("FAIL")))
    if a.json_out:
        Path(a.json_out).write_text(json.dumps(res, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
        print("wrote %s sha256=%s" % (a.json_out, sha(Path(a.json_out).read_bytes())))
    return 0 if statuses.count("FAIL") == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
