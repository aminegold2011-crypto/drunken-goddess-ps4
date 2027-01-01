import json, sys
d = json.load(open(sys.argv[1]))
for k, v in sorted(d["targets"].items()):
    ts = v["text_scan"]
    print(f'{k:52s} {v["before_errors"]:3d}/{v["before_markers"]:3d} -> {v["after_errors"]:3d}/{v["after_markers"]:3d} clean={v["clean_0e_0mk"]} hyp={ts["hypothesis_tags"]} note={ts["markers_note"]} il={ts["markers_il"]} nf={ts["markers_notfound"]} bytes={v["bytes"]} lines={v["lines"]} sha={v["sha256_override"][:12]}')
print("before", d["before"])
print("after", d["after"])
print("conservation", d["conservation"])
print("regressions", len(d["regressions"]), d["regressions"][:5])
print("non_target_changes", d["non_target_changes"][:10])
