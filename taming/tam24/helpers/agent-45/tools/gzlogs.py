import gzip, shutil
from pathlib import Path

E = Path(r"C:\dgps4-a45\work\tam24_m45\evidence")
for p in sorted(E.glob("*.log")):
    gz = p.with_name(p.name + ".gz")
    with open(p, "rb") as fi, gzip.GzipFile(filename=str(gz), mode="wb", compresslevel=9, mtime=0) as fo:
        shutil.copyfileobj(fi, fo)
    print(p.name, p.stat().st_size, "->", gz.name, gz.stat().st_size)
print("TOTAL GZ:", sum(g.stat().st_size for g in E.glob("*.log.gz")))
