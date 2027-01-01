import pathlib, json
canon = pathlib.Path(r"C:\dgps4-cache\analysis\video_prepared_720\movies\movie_68.mp4").read_bytes()
new = pathlib.Path(r"C:\dgps4-a54\work\fix09_a54\regen_owner\movies\movie_68.mp4").read_bytes()
def children(b, start, end):
    out=[]; o=start
    while o+8<=end:
        sz=int.from_bytes(b[o:o+4],"big"); typ=b[o+4:o+8].decode("latin1"); hdr=8
        if sz==1: sz=int.from_bytes(b[o+8:o+16],"big"); hdr=16
        elif sz==0: sz=end-o
        if sz<8: break
        out.append((typ,o,sz,hdr)); o+=sz
    return out
moov=(32, 32+22015)
kids=children(canon, moov[0]+8, moov[1])
print("moov children:", [(t,o,s) for t,o,s,h in kids])
for t,o,s,h in kids:
    if t in ("trak","mdia","minf","stbl"):
        pass
# descend path containing 5687
def descend(b, start, end, depth=0):
    for t,o,s,h in children(b, start, end):
        if o <= 5687 < o+s:
            print("  "*depth, t, o, s)
            if t in ("trak","mdia","minf","stbl"):
                descend(b, o+h, o+s, depth+1)
descend(canon, moov[0]+8, moov[1])
# diff counts in moov and mdat
def cnt(a,b,lo,hi): return sum(1 for i in range(lo,min(hi,len(a),len(b))) if a[i]!=b[i])
print("moov diffs", cnt(canon,new,32,32+22015))
print("mdat region diffs (aligned)", cnt(canon,new,22055,min(len(canon),len(new))))
print("moov byte 5680-5700 canon", canon[5680:5700].hex())
print("moov byte 5680-5700 new  ", new[5680:5700].hex())
# stsz sample count / sizes first diff sample index: stsz box layout: 4 version/flags + 4 sample_size + 4 sample_count + entries
for t,o,s,h in children(canon, 32+8, 32+22015):
    pass
def find_box(b, start, end, name):
    res=[]
    for t,o,s,h in children(b, start, end):
        if t==name: res.append((o,s,h))
        if t in ("trak","mdia","minf","stbl"): res += find_box(b,o+h,o+s,name)
    return res
for name in ("stsz","stco","co64","stts","stss"):
    for o,s,h in find_box(canon, 40, 22047, name):
        ss=int.from_bytes(canon[o+12:o+16],"big"); sc=int.from_bytes(canon[o+8:o+12],"big") if name=="stsz" else None
        print(name, "at", o, "size", s, "sample_count" if name=="stsz" else "", sc)
        if name=="stsz":
            # first differing entry vs new
            diff_entries=[]
            for k in range(sc):
                a=int.from_bytes(canon[o+20+4*k:o+24+4*k],"big"); bb=int.from_bytes(new[o+20+4*k:o+24+4*k],"big")
                if a!=bb: diff_entries.append((k,a,bb))
            print("  stsz differing entries:", len(diff_entries), "first:", diff_entries[:10], "last:", diff_entries[-3:])
