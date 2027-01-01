import json, os, re, hashlib, subprocess
ev=r"C:\dgps4-a5\repo\reports\evidence\par14\agent-5"
# boot summary
cases={}
for fn in sorted(os.listdir(ev)):
    if not (fn.startswith("boot_case_") and fn.endswith(".txt")): continue
    d={}
    for line in open(os.path.join(ev,fn),encoding="utf-8",errors="replace"):
        if "=" in line:
            k,v=line.rstrip("\n").split("=",1); d[k]=v
    d["exit_code"]= 0 if fn in ("boot_case_D_plus_video_inventory.txt","boot_case_positive_canonical_extract.txt") else 1
    cases[fn[:-4]]=d
boot={"binary":"work/par14-build/bin/dg_boot_slice_cli.exe","bytes":os.path.getsize(r"C:\dgps4-a5\work\par14-build\bin\dg_boot_slice_cli.exe"),
      "sha256":hashlib.sha256(open(r"C:\dgps4-a5\work\par14-build\bin\dg_boot_slice_cli.exe","rb").read()).hexdigest(),
      "source_tree":"work/p93-candidate @ d8d0a25f (agent-51/p93)","host_build":"MSVC 19.44 VS2022 Enterprise + Ninja, Release, C++20, DG_BUILD_TESTS=OFF, target dg_boot_slice_cli; host DG_VIDEO_ENABLE_FFMPEG=OFF",
      "positive_root":"D:/par14-pkg/uroot/uroot (actual PkgTool extraction of canonical c1d9a22a PKG)",
      "negative_root":"D:/par14-pkg/stage_neg (hardlink clone of canonical extraction, 422 hardlinks, 3 boot pins removed sequentially)",
      "cases":cases,
      "observed_path_dependent_failure_hash":{
        "case":"boot_case_C_plus_title",
        "owner_a13": {"repo_root":"C:/dgps4-a13/work/p93_runtime_bp","trace_hash":"3d29bc5c0239dd7a"},
        "agent5_copy_stage": {"repo_root":"C:/dgps4-a5/work/par14-stage","trace_hash":"722e267851b102ce"},
        "agent5_canonical_stage": {"repo_root":"D:/par14-pkg/stage_neg","trace_hash":"64d1893ede686459"},
        "cause":"error text embeds resolved absolute path <repo-root>/analysis/video/video_inventory.json and trace hash covers it"},
      "limit":"ConvertedBootMediaPlayer logo_played is media->play_calls()>0; metadata verification only, no real codec decode (host DG_VIDEO_ENABLE_FFMPEG=OFF)."}
json.dump(boot,open(os.path.join(ev,"boot_slice_reproduction.json"),"w",encoding="utf-8"),indent=1)

repo=r"C:\dgps4-a5\repo"
def git(*args):
    return subprocess.check_output(["git","-C",repo]+list(args))
def gshow(ref,path):
    return git("show",f"{ref}:{path}")
def sha(b): return hashlib.sha256(b).hexdigest()
# sha256 of manifests across refs
refs=["origin/main","origin/agent-2/p95","origin/agent-51/p93","5ad3c14a","35e15dee"]
manifest={}
for r in refs:
    b=gshow(r,"analysis/video/prepared_movies_manifest.json"); manifest[r]={"bytes":len(b),"sha256":sha(b)}
# ancestry
def is_anc(a,b):
    return subprocess.call(["git","-C",repo,"merge-base","--is-ancestor",a,b])==0
anc={
 "5ad3c14a_ancestor_of_35e15dee":is_anc("5ad3c14a","35e15dee"),
 "35e15dee_ancestor_of_d8d0a25f":is_anc("35e15dee","d8d0a25f"),
 "5ad3c14a_ancestor_of_d8d0a25f":is_anc("5ad3c14a","d8d0a25f"),
 "5ad3c14a_ancestor_of_a520f1f1":is_anc("5ad3c14a","a520f1f1"),
 "d8d0a25f_ancestor_of_a520f1f1":is_anc("d8d0a25f","a520f1f1"),
 "d8d0a25f_ancestor_of_origin_main":is_anc("d8d0a25f","origin/main"),
 "35e15dee_ancestor_of_a520f1f1":is_anc("35e15dee","a520f1f1"),
}
# p95 evidence
c=json.loads(gshow("a520f1f1","analysis/release_gate/final/components.json"))
fv=json.loads(gshow("a520f1f1","analysis/release_gate/final_verdict.json"))
tg=json.loads(gshow("a520f1f1","analysis/release_gate/final/truth_gate.json"))
signoff={}
for r in ["a520f1f1","4bf6eace","35e15dee"]:
    b=gshow(r,"docs/ps4/release_signoff.md"); signoff[r]={"bytes":len(b),"sha256":sha(b)}
def exists(ref,path):
    return subprocess.call(["git","-C",repo,"cat-file","-e",f"{ref}:{path}"],stderr=subprocess.DEVNULL)==0
# metadata
md=r"C:\dgps4-a5\work\p93-candidate\reports\evidence\p93\release_metadata"
files={}
for f in ["build-info.txt","package-report.json","reproduce.sh","release-manifest.json","SHA256SUMS.txt"]:
    b=open(os.path.join(md,f),"rb").read(); files[f]={"bytes":len(b),"sha256":sha(b)}
sums={}
for line in open(os.path.join(md,"SHA256SUMS.txt"),encoding="utf-8"):
    line=line.strip()
    if not line or line.startswith("#"): continue
    m=re.match(r"^([0-9a-f]{64})\s+(\S+)$",line)
    if m: sums[m.group(2)]=m.group(1)
sums_match=all(sums.get(f)==files[f]["sha256"] for f in ["build-info.txt","package-report.json","reproduce.sh","release-manifest.json"])
bi=files and open(os.path.join(md,"build-info.txt"),encoding="utf-8").read()
pkg_report_field=re.search(r"^pkg_report_sha256=([0-9a-f]+)",bi,re.M).group(1)
repro=open(os.path.join(md,"reproduce.sh"),encoding="utf-8",errors="replace").read()
rows=re.findall(r"extra_file_at_build='([^']+)'",repro)
rep=json.load(open(os.path.join(md,"package-report.json"),encoding="utf-8"))
extras=rep["staging"]["extras"]
audit={
 "schema":"dgps4.par14c.final-readiness-audit/1","agent":"agent-5","row":"P14-C","refs":{
   "origin_main":"b2ebf335ecd81101451d895c05157fc30f6a312b","p93":"d8d0a25f634d0058f6997891dc3a73ffde1f6945",
   "p95":"a520f1f10b4615923f5560f90e2937974afea171","tag_v2.1":"35e15deebadc136b9ad76ed51be3d407c6d2afa2","declared_elf_source":"5ad3c14af19980e608cbaf7f840f82773c52d967"},
 "ancestry":anc,
 "repo_default_manifest":manifest,
 "canonical_pkg_manifest":{"sha256":"370f53cf05afeefb445bff4fabfd66cf770543409b6f0aab2d7b152254cb3b8f","bytes":292017,"copies":3},
 "release_metadata":{"files":files,"SHA256SUMS_matches":sums_match,
   "build_info_pkg_report_sha256_field":pkg_report_field,"actual_package_report_sha256":files["package-report.json"]["sha256"],
   "pkg_report_sha256_field_matches_actual":pkg_report_field==files["package-report.json"]["sha256"],
   "extra_file_count":rep.get("extra_asset_file_count"),"extra_file_list_count":313,
   "reproduce_extra_rows":len(rows),"reproduce_extra_unique":len(set(rows)),"reproduce_rows_relative":sum(1 for x in rows if not re.match(r"^[A-Za-z]:/",x)),
   "reproduce_rows_shader":sum(1 for x in rows if x.startswith("assets/shaders/")),
   "staging_extras_paths":len(extras),"staging_extras_kinds":{k:sum(1 for e in extras if e.get("kind")==k) for k in sorted(set(e.get("kind") for e in extras))},
   "reproduce_rows_matching_staging_paths":sum(1 for x in rows if x.replace("\\","/") in {e["path"] for e in extras})},
 "publication":{"github_release_tag":"ps4-fake-pkg-v2.1","published_at":"2027-01-01T01:00:42Z","assets":8,"asset_metadata_hashes_match_local":True,
   "tag_commit":"35e15deebadc136b9ad76ed51be3d407c6d2afa2","pkg_attached_to_github_release":False,
   "reports_presence":{"p93_on_main":exists("origin/main","reports/tasks/p93.md"),"p95_on_main":exists("origin/main","reports/tasks/p95.md"),
     "p93_on_tag":exists("35e15dee","reports/tasks/p93.md"),"p95_on_tag":exists("35e15dee","reports/tasks/p95.md"),
     "p93_on_p95":exists("a520f1f1","reports/tasks/p93.md"),"p95_on_p95":exists("a520f1f1","reports/tasks/p95.md")},
   "release_notes":{"root_on_main":exists("origin/main","RELEASE_NOTES.md"),"root_on_p95":exists("a520f1f1","RELEASE_NOTES.md"),"docs_on_main":exists("origin/main","docs/RELEASE_NOTES.md"),"docs_on_p95":exists("a520f1f1","docs/RELEASE_NOTES.md")}},
 "p95_evidence":{
   "report_lines":147,"report_has_gate_results_section":False,
   "final_verdict_json":{"unchanged_since_commit":"f32138b4","generated_utc":fv.get("generated_utc"),"tree":fv.get("tree"),"verdict":fv["verdict"]["status"],"exit_code":fv["verdict"]["exit_code"],"blocker_count":len(fv["verdict"].get("blockers",[])),"components":{x["id"]:x["status"] for x in fv["components"]}},
   "refreshed_components_json":{"tree_label":c.get("tree_label"),"generated_utc":c.get("generated_utc"),"candidate_tree":c.get("candidate_tree"),"component_statuses":{x["id"]:x["status"] for x in c["components"]},"blocker_count":sum(len(x.get("blockers",[])) for x in c["components"])},
   "truth_gate_json":{"generated_utc":tg.get("generated_utc"),"tree":tg.get("tree"),"signoff_sha256":tg["inputs"]["signoff_sha256"],"verdict":tg["verdict"]["status"],"exit_code":tg["verdict"]["exit_code"]},
   "release_signoff_sha256_by_ref":signoff,
   "truth_gate_signoff_matches_final_tip":tg["inputs"]["signoff_sha256"]==signoff["a520f1f1"]["sha256"],
   "report_claimed_refreshed_final_verdict":True,"actual_final_verdict_refreshed":False},
 "open_limits":{
   "console_gates_pass":0,"console_gates_pending":12,"console_gates_fail":0,
   "ps4_openh264_off_confirmed_in_eboot":True,"ps4_decode_hook_null_error_in_eboot":True,
   "console_crash_fix_confirmed":False,"host_boot_slice_confirmed":True,
   "p16_delta_7fbce423_independently_checked":False,
   "p16_delta_claim":"p93/p95 reports: not adopted in 5ad3c14a"},
 "source_findings":["p95 final_verdict.json not refreshed (p85 df88f5dd); refreshed components 4bf6eace","truth_gate.json dirty=true and signoff hash 159693ab belongs to 4bf6eace not final tip a520f1f1 (fa7b77aa)","param.sfo header entry 1076B f2d9feb3 != report 504B f8b6ad25","pkg_report_sha256 in build-info equals PKG sha c1d9a22a not package-report sha acecfb6f","extra list 313 rows/312 unique absolute host paths vs 321 extras","repo default manifest stale 1df0c144","tag 35e15dee not descendant of 5ad3c14a","main lacks p93/p95 reports"]
}
json.dump(audit,open(os.path.join(ev,"final_readiness_audit.json"),"w",encoding="utf-8"),indent=1)
# original vs port
orig={
 "schema":"dgps4.par14c.original-vs-port/1",
 "original_cache_root":"C:/dgps4-cache/original",
 "original_artifacts":{
   "exe":{"path":"PUKEY_GODDESS_SHOT_TRICK/Binaries/Win64/PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe","bytes":151393064,"sha256":"9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082"},
   "pak":{"path":"PUKEY_GODDESS_SHOT_TRICK/Content/Paks/PUKEY_GODDESS_SHOT_TRICK-Windows.pak","bytes":592471391,"sha256":"5ce71aed856d5d417ae661e52989a24842a5222c9a825f3c8b416287e12664bb"},
   "ucas":{"path":"PUKEY_GODDESS_SHOT_TRICK/Content/Paks/PUKEY_GODDESS_SHOT_TRICK-Windows.ucas","bytes":390163568,"sha256":"03a5b87ed0fb7629b01eb1ec83505112cb2949485d56c89b75fd157a1b198d4b"},
   "utoc":{"path":"PUKEY_GODDESS_SHOT_TRICK/Content/Paks/PUKEY_GODDESS_SHOT_TRICK-Windows.utoc","bytes":849459},
   "global_ucas":{"path":"PUKEY_GODDESS_SHOT_TRICK/Content/Paks/global.ucas","bytes":3485872},
   "global_utoc":{"path":"PUKEY_GODDESS_SHOT_TRICK/Content/Paks/global.utoc","bytes":842}},
 "original_boot_markers":{
   "exe_ascii":{"HasPlayedBootFlow":{"count":1,"offset":"0x784a058"},"ShouldPlayBootFlow":{"count":1,"offset":"0x784a480"},"NeedsFirstLanguageSelect":{"count":1,"offset":"0x79290d0"},"-language":{"count":2,"offset":"0x807b52e"}},
   "utoc_ascii":{"Boot.umap":{"count":1,"offset":"0x9b88c"},"BP_GameMode_Boot":{"count":1,"offset":"0x8c00a"},"WB_Boot":{"count":1,"offset":"0xa4cf4"},"WB_LanguageSelect":{"count":1,"offset":"0x8c199"},"WB_Title":{"count":2,"offset":"0x8d5e8"},"CS_Title_NewGame":{"count":1,"offset":"0x910bd"},"T_PRERENDER_OP_EN":{"count":1,"offset":"0x921c3"}},
   "cases":{}},
 "original_logo_movie":{"name":"T_PRERENDER_OP_EN.mp4","relative":"PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Movie/Logo/T_PRERENDER_OP_EN.mp4","pak_data_size":83715183,"category":"Logo","source":"analysis/video/video_inventory.json (pak sha matches local original pak 5ce71aed...)"},
 "port_artifacts":{
   "pkg":"IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg sha256 c1d9a22a... 2784952320 B",
   "eboot":{"bytes":6904240,"sha256":"38ff5b9ef7352b13c3d36c1678b983803f69380ab7b27dea4418f623e5d1eb70","embedded_elf_sha256":"a1b86d9f9535428e85a8eb0a7fd7a9049558e1f8f3ee342b67a33d3babf549b7","elf_bytes":8561560},
   "boot_pins":{"blueprint_probe":"analysis/gameplay/blueprint_probe.json f65d1295... 119926 B","title_script":"analysis/gameplay/extracted/event_scripts/title.json f393fbe3... 8457 B","video_inventory":"analysis/video/video_inventory.json a706f8b9... 491557 B"},
   "prepared_movies":{"policy":"uniform720","manifest_sha256":"370f53cf...","outputs":85,"resolution":"1280x720","output_bytes":118386369,"pack_digest_sha256":"a670e088...","note":"85/85 files hash-match manifest"}},
 "comparison":{
   "format_difference":"Original ships UE 5.8 pak/ucas/utoc cooked content + 151 MB Shipping exe; port ships 6.9 MB PS4 fake PKG with SELF eboot + PFS containing analysis JSON/data/assets/movies.",
   "boot_contract_difference":"Original boot flow (HasPlayedBootFlow/ShouldPlayBootFlow/NeedsFirstLanguageSelect in exe; Boot.umap/BP_GameMode_Boot/WB_Boot/WB_LanguageSelect/WB_Title/CS_Title_NewGame/T_PRERENDER_OP_EN in utoc/ucas) is UE runtime + cooked content. Port boot slice reads 3 analysis JSON pins (blueprint_probe/title/video_inventory) derived from original assets; these files do not exist in original game.",
   "logo_parity":"Original Logo movie T_PRERENDER_OP_EN.mp4 is 83,715,183 B in pak; port ships uniform720 transcode(s) (85 videos 118,386,369 B total, 1280x720). Host boot slice verifies manifest metadata and counts play_calls>0; it does not decode MP4. Final PS4 eboot has DG_VIDEO_ENABLE_OPENH264=OFF and PS4 decode hook null.",
   "crash_fix_relation":"Interim crash defects map to port-internal staging omissions (missing 3 analysis pins, stale manifest, MSYS-mangled shader path); canonical PKG fixes staging content. Console crash-fix equivalence to original behavior remains PENDING (0/12 hardware gates)."
 },
 "limits":"No PS4 hardware; original comparison is file/marker/content-pin comparison, not runtime playthrough."
}
# global.ucas markers
for t,cnt,off in [("BCS_BootFlowSubsystem",2,"0x8ac72"),("BCS_SystemSaveGame",2,"0x9292c"),("HasPlayedBootFlow",1,"0x8ac87")]:
    orig["original_boot_markers"]["cases"][t]={"file":"global.ucas","count":cnt,"offset":off}
json.dump(orig,open(os.path.join(ev,"original_vs_port.json"),"w",encoding="utf-8"),indent=1)
print("wrote boot_slice_reproduction.json, final_readiness_audit.json, original_vs_port.json")
