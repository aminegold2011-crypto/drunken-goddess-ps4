import pathlib, hashlib, json
canon = pathlib.Path(r"C:\dgps4-cache\analysis\video_prepared_720\movies\movie_68.mp4").read_bytes()
new = pathlib.Path(r"C:\dgps4-a54\work\fix09_a54\regen_owner\movies\movie_68.mp4").read_bytes()
print("len canon/new", len(canon), len(new))
# first differing offset
n = min(len(canon), len(new))
first = next((i for i in range(n) if canon[i] != new[i]), None)
print("first diff offset", first)
if first is not None:
    print("canon ctx", canon[max(0,first-24):first+40].hex())
    print("new   ctx", new[max(0,first-24):first+40].hex())
# find all diff offsets (aligned)
raw_diffs = [i for i in range(n) if canon[i] != new[i]]
print("aligned diff byte count", len(raw_diffs), "first 20", raw_diffs[:20], "last 10", raw_diffs[-10:])
# parse top-level boxes
def boxes(b, start=0, end=None):
    end = len(b) if end is None else end
    out=[]; o=start
    while o+8 <= end:
        sz=int.from_bytes(b[o:o+4],"big"); typ=b[o+4:o+8].decode("latin1"); hdr=8
        if sz==1:
            sz=int.from_bytes(b[o+8:o+16],"big"); hdr=16
        elif sz==0:
            sz=end-o
        if sz<8 or o+sz>end+8: out.append((typ,o,sz,"BROKEN")); break
        out.append((typ,o,sz,hdr)); o+=sz
    return out
for label, b in (("canon",canon),("new",new)):
    print(label, "boxes", [(t,o,s) for t,o,s,h in boxes(b)])
