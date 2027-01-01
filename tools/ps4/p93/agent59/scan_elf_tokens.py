import hashlib
import json
import sys
from pathlib import Path

TOKENS = [
    b"C:/",
    b"C:\\",
    b"Program Files",
    b"Users",
    b"dgps4-",
    b"/c/",
]
GOOD = b"/app0/assets/shaders"


def nul_delimited_offsets(data: bytes, needle: bytes):
    """Offsets where needle is immediately preceded by NUL (or offset 0) and followed by NUL."""
    res = []
    start = 0
    while True:
        i = data.find(needle, start)
        if i < 0:
            break
        before_ok = i == 0 or data[i - 1] == 0
        end = i + len(needle)
        after_ok = end == len(data) or data[end] == 0
        res.append({"offset": i, "nul_wrapped": bool(before_ok and after_ok)})
        start = i + 1
    return res


def scan(path: Path):
    data = path.read_bytes()
    out = {
        "path": str(path),
        "bytes": len(data),
        "sha256": hashlib.sha256(data).hexdigest(),
        "token_counts": {},
        "token_first_strings": {},
        "good_shader_token_occurrences": nul_delimited_offsets(data, GOOD),
    }
    for tok in TOKENS:
        c = data.count(tok)
        out["token_counts"][tok.decode("ascii", "replace")] = c
        if c:
            i = data.find(tok)
            snippet = data[i:i + 120].split(b"\x00", 1)[0]
            out["token_first_strings"][tok.decode("ascii", "replace")] = {
                "offset": i,
                "text": snippet.decode("utf-8", "replace"),
            }
    out["host_shader_path_string"] = b"Program Files/Git/app0/assets/shaders" in data
    out["clean"] = (
        out["token_counts"]["Program Files"] == 0
        and out["token_counts"]["C:/"] == 0
        and out["token_counts"]["C:\\"] == 0
        and not out["host_shader_path_string"]
        and any(o["nul_wrapped"] for o in out["good_shader_token_occurrences"])
    )
    return out


def main(argv):
    results = {}
    for p in argv[1:]:
        path = Path(p)
        results[path.name] = scan(path)
    print(json.dumps(results, indent=1))


if __name__ == "__main__":
    main(sys.argv)
