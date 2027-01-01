#!/usr/bin/env python3
"""Independent Python ISO-BMFF audio sample-table parser used to cross-check
the owner Mp4Demuxer audio accessors (FNV-1a table/data hashes)."""
import json
import struct
import sys
from pathlib import Path

ROOT = Path(r"C:\dgps4-a47\work\fix05\original_movies")
VERIFY = Path(r"C:\dgps4-a47\work\fix05\owner_verify\out\verify.jsonl")
BASIS = 1469598103934665603
PRIME = 1099511628211
MASK = (1 << 64) - 1


def fnv_feed(h, data):
    for b in data:
        h = ((h ^ b) * PRIME) & MASK
    return h


def fnv_u64(h, v):
    return fnv_feed(h, struct.pack("<Q", v & MASK))


def boxes(data, start, end):
    p = start
    while p + 8 <= end:
        size, typ = struct.unpack(">I4s", data[p:p + 8])
        hdr = 8
        if size == 1:
            size = struct.unpack(">Q", data[p + 8:p + 16])[0]
            hdr = 16
        elif size == 0:
            size = end - p
        if size < hdr or p + size > end:
            break
        yield typ.decode("latin1"), p, p + hdr, p + size
        p += size


def child(data, start, end, typ):
    for t, b, p, e in boxes(data, start, end):
        if t == typ:
            return (p, e)
    return None


def be32(d, p):
    return struct.unpack(">I", d[p:p + 4])[0]


def be64(d, p):
    return struct.unpack(">Q", d[p:p + 8])[0]


def parse_esds_asc(data, p, e):
    # FullBox header (4) then descriptors.
    q = p + 4
    def read_len(q):
        n = 0
        for _ in range(4):
            b = data[q]; q += 1
            n = (n << 7) | (b & 0x7F)
            if not (b & 0x80):
                break
        return n, q
    while q < e:
        tag = data[q]; q += 1
        if tag == 0x03:  # ES_DescrTag: ES_ID(2)+flags(1)
            ln, q = read_len(q)
            q += 2
            flags = data[q]; q += 1
            if flags & 0x80: q += 2
            if flags & 0x40: q += 1
            if flags & 0x20: q += 2
        elif tag == 0x04:  # DecoderConfigDescrTag
            ln, q = read_len(q)
            q += 13
        elif tag == 0x05:  # DecSpecificInfoTag
            ln, q = read_len(q)
            return bytes(data[q:q + ln])
        else:
            ln, q = read_len(q)
            q += ln
    return b""


def parse_audio(path):
    data = path.read_bytes()
    moov = child(data, 0, len(data), "moov")
    if not moov:
        return None
    result = None
    for t, tb, tp, te in boxes(data, moov[0], moov[1]):
        if t != "trak":
            continue
        mdia = child(data, tp, te, "mdia")
        if not mdia:
            continue
        hdlr = child(data, mdia[0], mdia[1], "hdlr")
        if not hdlr or data[hdlr[0] + 8:hdlr[0] + 12] != b"soun":
            continue
        mdhd = child(data, mdia[0], mdia[1], "mdhd")
        ver = data[mdhd[0]]
        if ver == 1:
            timescale = be32(data, mdhd[0] + 20)
        else:
            timescale = be32(data, mdhd[0] + 12)
        minf = child(data, mdia[0], mdia[1], "minf")
        stbl = child(data, minf[0], minf[1], "stbl")
        sp, se = stbl
        stsd = child(data, sp, se, "stsd")
        # stsd: fullbox 4 + entry_count 4, then sample entry
        ep = stsd[0] + 8
        fmt = data[ep + 4:ep + 8].decode("latin1")
        channels = struct.unpack(">H", data[ep + 24:ep + 26])[0]
        sample_rate = struct.unpack(">I", data[ep + 32:ep + 36])[0] >> 16
        esds = child(data, ep + 36, be32(data, ep) + ep, "esds")
        asc = parse_esds_asc(data, esds[0], esds[1]) if esds else b""

        stts = child(data, sp, se, "stts")
        n = be32(data, stts[0] + 4)
        deltas = []
        for i in range(n):
            cnt, delta = struct.unpack(">II", data[stts[0] + 8 + i * 8:stts[0] + 16 + i * 8])
            deltas.extend([delta] * cnt)
        ctts = child(data, sp, se, "ctts")
        cts = [0] * len(deltas)
        if ctts:
            cn = be32(data, ctts[0] + 4)
            cv = data[ctts[0]]
            ci = 0
            for i in range(cn):
                off = ctts[0] + 8 + i * 8
                cnt, offv = struct.unpack(">II", data[off:off + 8])
                if cv == 1:
                    offv = struct.unpack(">i", data[off + 4:off + 8])[0]
                for _ in range(cnt):
                    if ci < len(cts):
                        cts[ci] = offv
                    ci += 1
        stsz = child(data, sp, se, "stsz")
        sample_size = be32(data, stsz[0] + 4)
        scount = be32(data, stsz[0] + 8)
        if sample_size == 0:
            sizes = list(struct.unpack(">%dI" % scount, data[stsz[0] + 12:stsz[0] + 12 + scount * 4]))
        else:
            sizes = [sample_size] * scount
        stsc = child(data, sp, se, "stsc")
        sn = be32(data, stsc[0] + 4)
        runs = []
        for i in range(sn):
            fc, spc, sdi = struct.unpack(">III", data[stsc[0] + 8 + i * 12:stsc[0] + 20 + i * 12])
            runs.append((fc, spc))
        stco = child(data, sp, se, "stco")
        co64 = child(data, sp, se, "co64")
        if stco:
            cn = be32(data, stco[0] + 4)
            chunks = list(struct.unpack(">%dI" % cn, data[stco[0] + 8:stco[0] + 8 + cn * 4]))
        else:
            cn = be32(data, co64[0] + 4)
            chunks = list(struct.unpack(">%dQ" % cn, data[co64[0] + 8:co64[0] + 8 + cn * 8]))
        chunk_count = len(chunks)
        samples = []
        si = 0
        for ri, (fc, spc) in enumerate(runs):
            lc = runs[ri + 1][0] - 1 if ri + 1 < len(runs) else chunk_count
            for c in range(fc, lc + 1):
                if c < 1 or c > chunk_count:
                    continue
                off = chunks[c - 1]
                for _ in range(spc):
                    if si >= scount:
                        break
                    samples.append((off, sizes[si]))
                    off += sizes[si]
                    si += 1
        # PTS/DTS: stbl order
        sample_rows = []
        dts = 0
        for i in range(min(si, len(deltas))):
            dur = deltas[i]
            sample_rows.append((samples[i][0], samples[i][1], dts, dts + cts[i], dur))
            dts += dur
        result = {"timescale": timescale, "channels": channels, "sampleRate": sample_rate,
                  "asc": asc.hex(), "samples": sample_rows, "data": data}
        break
    return result


def main():
    owner = [json.loads(l) for l in open(VERIFY, encoding="utf-8").read().splitlines()[1:]]
    by_rel = {r["rel"]: r for r in owner}
    mismatches = []
    checked = 0
    total_samples = 0
    total_bytes = 0
    audio_movies = 0
    for path in sorted(ROOT.rglob("*.mp4")):
        rel = path.relative_to(ROOT).as_posix()
        o = by_rel[rel]
        parsed = parse_audio(path)
        if parsed is None:
            if o["audio"]["present"]:
                mismatches.append((rel, "python found no audio track but owner present"))
            continue
        audio_movies += 1
        a = o["audio"]
        if not a["present"]:
            mismatches.append((rel, "owner missing audio track"))
            continue
        rows = parsed["samples"]
        total_samples += len(rows)
        total_bytes += sum(r[1] for r in rows)
        if len(rows) != a["audioSamplesSize"] or len(rows) != a["sampleCount"]:
            mismatches.append((rel, f"sample count py={len(rows)} owner size={a['audioSamplesSize']} count={a['sampleCount']}"))
        if parsed["timescale"] != a["timescale"]:
            mismatches.append((rel, f"timescale py={parsed['timescale']} owner={a['timescale']}"))
        if parsed["asc"] != a["ascHex"]:
            mismatches.append((rel, f"asc py={parsed['asc']} owner={a['ascHex']}"))
        if parsed["channels"] != a["channels"] or parsed["sampleRate"] != a["sampleRate"]:
            mismatches.append((rel, f"channels/sr py={parsed['channels']}/{parsed['sampleRate']} owner={a['channels']}/{a['sampleRate']}"))
        # hashes
        th = BASIS
        dh = BASIS
        data = parsed["data"]
        for (off, size, dts, pts, dur) in rows:
            for v in (off, size, dts, pts, dur):
                th = fnv_u64(th, v)
            dh = fnv_feed(dh, data[off:off + size])
        th_hex = f"{th:016x}"
        dh_hex = f"{dh:016x}"
        if th_hex != a["tableHash64"]:
            mismatches.append((rel, f"tableHash py={th_hex} owner={a['tableHash64']}"))
        if dh_hex != a["ptrDataHash64"] or dh_hex != a["readDataHash64"]:
            mismatches.append((rel, f"dataHash py={dh_hex} owner ptr={a['ptrDataHash64']} read={a['readDataHash64']}"))
        if a["ptrAllOk"] != len(rows) or a["readAllOk"] != len(rows):
            mismatches.append((rel, f"allOk ptr={a['ptrAllOk']} read={a['readAllOk']} rows={len(rows)}"))
        if not a["allInBounds"] or not a["dtsStrictlyIncreasing"] or not a["audioPtsEqDts"]:
            mismatches.append((rel, f"invariants inBounds={a['allInBounds']} dts={a['dtsStrictlyIncreasing']} ptsEqDts={a['audioPtsEqDts']}"))
        checked += 1
    print(f"audio movies parsed={audio_movies} checked={checked} samples={total_samples} bytes={total_bytes}")
    print(f"mismatches={len(mismatches)}")
    for m in mismatches[:20]:
        print("  ", m)
    return 0 if not mismatches else 1


if __name__ == "__main__":
    sys.exit(main())
