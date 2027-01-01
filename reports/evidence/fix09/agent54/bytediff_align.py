import pathlib
canon = pathlib.Path(r"C:\dgps4-cache\analysis\video_prepared_720\movies\movie_68.mp4").read_bytes()
new = pathlib.Path(r"C:\dgps4-a54\work\fix09_a54\regen_owner\movies\movie_68.mp4").read_bytes()
start = 22063
n = len(canon)
first = next((i for i in range(start, n) if canon[i] != new[i]), None)
print("first mdat diff at", first, "offset into mdat", first-start)
print("canon ctx", canon[first-40:first+40].hex())
print("new   ctx", new[first-40:first+40].hex())
# test insertion of 1 byte at position first: canon[first:] vs new[first+1:]?
def cmp_shift(pos):
    tail_c = canon[pos:]; tail_n = new[pos+1:]
    return tail_c == tail_n, len(tail_c), len(tail_n)
for pos in range(first-2, first+3):
    ok, lc, ln = cmp_shift(pos)
    print("insert-at", pos, "tail_equal_after_skip1:", ok, lc, ln)
# also check whether canonical is new with one byte deleted at first
a = canon[first-16:first+16]; b = new[first-16:first+17]
print("canon slice", a.hex())
print("new slice  ", b.hex())
# Check tail equality allowing insertion at first+? by longest common suffix
i=0
while i < n and canon[n-1-i] == new[len(new)-1-i]: i+=1
print("common suffix bytes:", i, "=> first diff from end at canon", n-i, "new", len(new)-i)
# prefix common
j=0
while j < n and canon[j] == new[j]: j+=1
print("common prefix bytes:", j)
