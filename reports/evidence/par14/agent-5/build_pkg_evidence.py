import json, hashlib, os, re, subprocess
root=r"D:\par14-pkg\uroot\uroot"
ev=r"C:\dgps4-a5\repo\reports\evidence\par14\agent-5"
os.makedirs(ev,exist_ok=True)
man=json.load(open(os.path.join(root,"assets/prepared_movies_manifest.json"),encoding="utf-8"))
vids=man["videos"]
print("first video output keys:", list(vids[0]["output"].keys()))
print("sample output:", {k:vids[0]["output"].get(k) for k in list(vids[0]["output"].keys())[:10]})
dims=sorted(set((v["output"].get("width"), v["output"].get("height")) for v in vids))
print("dims",dims,"actions",sorted(set(v.get("action") for v in vids)))
lines=[]
ok_out=0; bad=[]
import re as _re
for v in vids:
    idx=int(v["index"]); inp=v["input"]; out=v["output"]
    isha=inp.get("sha256",""); osha=out.get("sha256","")
    obytes=out.get("bytes") or out.get("bytes_out") or out.get("size")
    action=v.get("action","")
    lines.append(f"{idx}\t{action}\t{isha}\t{osha}\t{obytes}\n")
    rel=v.get("output_relpath") or f"movies/movie_{idx:02d}.mp4"
    p=os.path.join(root, rel.replace("/", os.sep))
    if os.path.isfile(p):
        h=hashlib.sha256(open(p,"rb").read()).hexdigest(); sz=os.path.getsize(p)
        if h==osha and (obytes is None or sz==obytes): ok_out+=1
        else: bad.append((rel,sz,h,obytes,osha))
    else:
        bad.append((rel,"MISSING",None,obytes,osha))
dig=hashlib.sha256("".join(lines).encode()).hexdigest()
print("recomputed pack digest",dig,"manifest",man["summary"].get("pack_digest_sha256"),"match",dig==man["summary"].get("pack_digest_sha256"))
print("movies files matching manifest output sha/bytes:",ok_out,"/",len(vids),"bad",len(bad),bad[:3])
# report extras/shaders
rep=json.load(open(r"C:\dgps4-a5\work\p93-candidate\reports\evidence\p93\release_metadata\package-report.json"))
ex=rep["staging"]["extras"]
sh_rep={e["path"]:e for e in ex if e.get("kind")=="shader"}
sh_actual={}
for f in sorted(os.listdir(os.path.join(root,"assets","shaders"))):
    p=os.path.join(root,"assets","shaders",f); sh_actual["assets/shaders/"+f]={"bytes":os.path.getsize(p),"sha256":hashlib.sha256(open(p,"rb").read()).hexdigest()}
print("shader match", all(sh_rep[k]["sha256"]==v["sha256"] and sh_rep[k]["bytes"]==v["bytes"] for k,v in sh_actual.items()), len(sh_actual), len(sh_rep))
# collect verification findings
out={
 "task":"par14","row":"P14-C","agent":"agent-5","generated_utc":"2027-01-01T00:00:00Z",
 "pkg":{"url":"https://gofile.io/d/mIkbc6ge","filename":"IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg","bytes":2784952320,
        "sha256":"c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755","md5":"2ff15c6578807a96f54cb398f18ca41a","magic":"7f434e54",
        "server_host":"store-eu-par-22.gofile.io","file_id":"e0e540b3-c54d-4588-8dbd-55a3aa9aa773",
        "download_method":"gofile guest account + wt.obf.js generateWT + contents API + Cookie accountToken download (Node 22 fetch)"},
 "pkgtool":{"build":"LibOrbisPkg master 92a4e7f (dotnet 8 Release, self-built)","validate_rc":0,"validate_ok":28,"validate_fail":0,
            "listentries_rc":0,"listentries_entries":14,"extract_rc":0,"extract_files":422,"extract_bytes":2762823233},
 "payload_vs_package_report":{
   "staging_files":423,"staging_extras":321,"staging_assets":96,
   "extracted_files_matching_sha_bytes":421,"mismatches":0,
   "report_staging_not_in_pfs_extract":["sce_sys/icon0.png","sce_sys/param.sfo"],
   "pfs_extract_not_in_report_staging":["sce_sys/keystone"],
   "keystone_bytes":96,"about_right_sprx":{"bytes":102864,"sha256":"e3416f9c6152276b494982baf7b65ebcd8052274ffc42f95a776318022842b64","matches_report":True},
   "header_entries":{
     "PARAM_SFO":{"entry_index":9,"pkg_entry_bytes":1076,"pkg_entry_sha256":"f2d9feb375ac29d17de815b426f2325c1c28d2ffdd0c861a5259d4a6e703af2a",
                   "report_staging_bytes":504,"report_staging_sha256":"f8b6ad254decbdbdddb9cf96baa23f2a96b72efa62ca31181c2f80a991a5925a","match":False,
                   "sfo_tokens":["APP_TYPE","APP_VER","CONTENT_ID","DOWNLOAD_DATA_SIZE","PUBTOOLINFO","PUBTOOLVER","SYSTEM_VER","TITLE","TITLE_ID","VERSION","IV0000-DGOD00001_00-DRUNKENGODDESS00","Drunken Goddess Reflux","DGOD00001","1.00"]},
     "ICON0_PNG":{"entry_index":13,"pkg_entry_bytes":38221,"pkg_entry_sha256":"594aa72c10f0a0106599011788f4f1a1225f3d3b290fde442e93e2d860a1510e",
                  "report_staging_bytes":38221,"report_staging_sha256":"594aa72c10f0a0106599011788f4f1a1225f3d3b290fde442e93e2d860a1510e","match":True},
     "note":"pkg_extract 421/421 validation in package-report excludes both header entries; icon0 matches, param.sfo does not."}
 },
 "boot_pins":{
   "analysis/gameplay/blueprint_probe.json":{"bytes":119926,"sha256":"f65d1295f70028d79c125ce370d10f20cff5c79fef6c9543f98d83f7754a92f9","match":True},
   "analysis/gameplay/extracted/event_scripts/title.json":{"bytes":8457,"sha256":"f393fbe3eca5bf17a26304eeb232956f08a7791f76efb6e202af200c9a03756d","match":True},
   "analysis/video/video_inventory.json":{"bytes":491557,"sha256":"a706f8b9012a70c7389b613f1ea1e422e86ceb462394071f8036afc786080817","match":True}
 },
 "prepared_movies_manifest":{
   "expected_sha256":"370f53cf05afeefb445bff4fabfd66cf770543409b6f0aab2d7b152254cb3b8f","expected_bytes":292017,
   "copies":{p:hashlib.sha256(open(os.path.join(root,p),"rb").read()).hexdigest() for p in ["analysis/video/prepared_movies_manifest.json","assets/prepared_movies_manifest.json","movies/prepared_movies_manifest.json"]},
   "policy":man.get("policy"),"summary_outputs":man["summary"]["outputs"],"summary_passed":man["summary"]["passed"],
   "output_resolutions":man["summary"].get("output_resolutions"),"pack_digest_declared":man["summary"].get("pack_digest_sha256"),
   "pack_digest_recomputed":dig,"pack_digest_match":dig==man["summary"].get("pack_digest_sha256"),
   "movie_files_matching_manifest":ok_out,"movie_files_total":len(vids),"movie_mismatches":bad[:5],
   "input_bytes":man["summary"].get("input_bytes"),"output_bytes":man["summary"].get("output_bytes"),
   "stale_manifest_1df0c144_files_in_extract":[]
 },
 "shaders":{"count":len(sh_actual),"all_match_report":all(sh_rep[k]["sha256"]==v["sha256"] and sh_rep[k]["bytes"]==v["bytes"] for k,v in sh_actual.items()),"files":sh_actual},
 "movies":{"movies_dir_mp4":len([f for f in os.listdir(os.path.join(root,"movies")) if f.endswith(".mp4")]),
           "assets_video_mp4":len([f for f in os.listdir(os.path.join(root,"assets","video")) if f.endswith(".mp4")])},
 "eboot":{"bytes":6904240,"sha256":hashlib.sha256(open(os.path.join(root,"eboot.bin"),"rb").read()).hexdigest()},
 "extract_layout":{"analysis":184,"assets":104,"data":43,"movies":86,"sce_module":2,"sce_sys":3,"eboot":1,
                   "note":"sce_sys=keystone, about/right.sprx, plus? recount files: 422 total; p95 report counted sce_sys 2 because maybe counted files differently"}
}
# recompute top-level dir file counts accurately
counts={}
for dp,dn,fn in os.walk(root):
    rel=os.path.relpath(dp,root)
    top=rel.split(os.sep)[0]
    if rel=='.':
        for f in fn: counts.setdefault('<root>',[]).append(f)
    else:
        for f in fn: counts[top]=counts.get(top,0)+1
print("top counts",counts)
out["extract_layout"]["top_dir_file_counts"]=counts
json.dump(out,open(os.path.join(ev,"pkg_verification.json"),"w",encoding="utf-8"),indent=1,sort_keys=False)
print("wrote pkg_verification.json", os.path.getsize(os.path.join(ev,"pkg_verification.json")))
