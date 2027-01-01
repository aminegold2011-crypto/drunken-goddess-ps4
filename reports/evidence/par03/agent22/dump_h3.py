import json

d = json.load(open(r"C:\dgps4-a22\work\par03\cand\analysis\gameplay\scoring_vectors.json", encoding="utf-8"))
for v in d["vectors"]:
    if v["id"].startswith("H3_U03") and v.get("runner") == "add_battle_xp":
        e = v["expected"]
        st = e["state"]
        keep = {k: st[k] for k in ["total_xp", "level", "lp", "max_lp", "difficulty", "run_alcohol_consumed"]}
        print(v["id"])
        print("  in ", json.dumps(v["inputs"], ensure_ascii=False, sort_keys=True))
        print("  res", json.dumps(e["result"], ensure_ascii=False, sort_keys=True))
        print("  st ", json.dumps(keep, ensure_ascii=False, sort_keys=True))
        print("  ev ", json.dumps(e["events"], ensure_ascii=False))
