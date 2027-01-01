"""Stdlib-only image codec + resampler for the DGPS4 parity screenshot tool.

Supports 8-bit PNG (gray, RGB, palette, gray+alpha, RGBA; non-interlaced),
uncompressed 24/32-bit BMP and binary PPM (P6).  JPEG is supported only when
Pillow is installed (optional).  No third-party package is required for the
PNG/BMP/PPM paths used by the parity harness and CI.

All image data is normalised to tightly packed RGB8 bytes (top-down,
``width * height * 3``).  Alpha is composited over a caller-supplied matte
colour (default black) and reported in the decode metadata.
"""

from array import array
import math
import struct
import zlib
from typing import Dict, List, Optional, Tuple

PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"


class ImageError(ValueError):
    """Raised for unsupported or malformed image inputs."""


def _paeth(a: int, b: int, c: int) -> int:
    p = a + b - c
    pa = p - a
    if pa < 0:
        pa = -pa
    pb = p - b
    if pb < 0:
        pb = -pb
    pc = p - c
    if pc < 0:
        pc = -pc
    if pa <= pb and pa <= pc:
        return a
    if pb <= pc:
        return b
    return c


def _unfilter_scanlines(raw: bytes, width: int, height: int, bpp: int) -> bytes:
    stride = width * bpp
    expected = height * (stride + 1)
    if len(raw) != expected:
        raise ImageError(
            "PNG decompressed size mismatch: got %d bytes, expected %d"
            % (len(raw), expected)
        )
    out = bytearray(height * stride)
    prev = bytearray(stride)
    pos = 0
    for y in range(height):
        ft = raw[pos]
        pos += 1
        row = raw[pos:pos + stride]
        pos += stride
        cur = bytearray(stride)
        if ft == 0:
            cur[:] = row
        elif ft == 1:  # Sub
            for i in range(bpp):
                cur[i] = row[i]
            for i in range(bpp, stride):
                cur[i] = (row[i] + cur[i - bpp]) & 0xFF
        elif ft == 2:  # Up
            for i in range(stride):
                cur[i] = (row[i] + prev[i]) & 0xFF
        elif ft == 3:  # Average
            for i in range(bpp):
                cur[i] = (row[i] + (prev[i] >> 1)) & 0xFF
            for i in range(bpp, stride):
                cur[i] = (row[i] + ((cur[i - bpp] + prev[i]) >> 1)) & 0xFF
        elif ft == 4:  # Paeth
            for i in range(bpp):
                cur[i] = (row[i] + prev[i]) & 0xFF
            for i in range(bpp, stride):
                a = cur[i - bpp]
                b = prev[i]
                c = prev[i - bpp]
                p = a + b - c
                pa = p - a
                if pa < 0:
                    pa = -pa
                pb = p - b
                if pb < 0:
                    pb = -pb
                pc = p - c
                if pc < 0:
                    pc = -pc
                if pa <= pb and pa <= pc:
                    pr = a
                elif pb <= pc:
                    pr = b
                else:
                    pr = c
                cur[i] = (row[i] + pr) & 0xFF
        else:
            raise ImageError("invalid PNG filter type %d on row %d" % (ft, y))
        out[y * stride:(y + 1) * stride] = cur
        prev = cur
    return bytes(out)


def _unfilter_scanlines_with_filter(raw: bytes, width: int, height: int, bpp: int) -> bytes:
    """Reference path kept for tests: same as _unfilter_scanlines."""
    return _unfilter_scanlines(raw, width, height, bpp)


def _composite_gray_alpha(gray_alpha: bytes, n: int, matte: Tuple[int, int, int]) -> bytes:
    out = bytearray(n * 3)
    mr, mg, mb = matte
    for i in range(n):
        a = gray_alpha[2 * i + 1]
        if a == 255:
            g = gray_alpha[2 * i]
            out[3 * i] = g
            out[3 * i + 1] = g
            out[3 * i + 2] = g
        else:
            g = gray_alpha[2 * i]
            ia = 255 - a
            out[3 * i] = (g * a + mr * ia + 127) // 255
            out[3 * i + 1] = (g * a + mg * ia + 127) // 255
            out[3 * i + 2] = (g * a + mb * ia + 127) // 255
    return bytes(out)


def _composite_rgba(rgba: bytes, n: int, matte: Tuple[int, int, int]) -> bytes:
    out = bytearray(n * 3)
    mr, mg, mb = matte
    for i in range(n):
        p = 4 * i
        a = rgba[p + 3]
        q = 3 * i
        if a == 255:
            out[q] = rgba[p]
            out[q + 1] = rgba[p + 1]
            out[q + 2] = rgba[p + 2]
        else:
            ia = 255 - a
            out[q] = (rgba[p] * a + mr * ia + 127) // 255
            out[q + 1] = (rgba[p + 1] * a + mg * ia + 127) // 255
            out[q + 2] = (rgba[p + 2] * a + mb * ia + 127) // 255
    return bytes(out)


def decode_png(data: bytes, matte: Tuple[int, int, int] = (0, 0, 0)) -> Tuple[int, int, bytes, Dict[str, object]]:
    if not data.startswith(PNG_SIGNATURE):
        raise ImageError("not a PNG file (bad signature)")
    pos = len(PNG_SIGNATURE)
    ihdr = None
    palette: Optional[bytes] = None
    trns: Optional[bytes] = None
    idat_parts: List[bytes] = []
    seen_iend = False
    while pos + 8 <= len(data):
        (length,) = struct.unpack(">I", data[pos:pos + 4])
        ctype = data[pos + 4:pos + 8]
        start = pos + 8
        end = start + length
        if end + 4 > len(data):
            raise ImageError("truncated PNG chunk %r" % (ctype,))
        cdata = data[start:end]
        (crc,) = struct.unpack(">I", data[end:end + 4])
        expect_crc = zlib.crc32(ctype + cdata) & 0xFFFFFFFF
        if crc != expect_crc:
            raise ImageError("PNG chunk %r CRC mismatch" % (ctype,))
        pos = end + 4
        if ctype == b"IHDR":
            if length != 13:
                raise ImageError("invalid IHDR length")
            ihdr = struct.unpack(">IIBBBBB", cdata)
        elif ctype == b"PLTE":
            palette = cdata
        elif ctype == b"tRNS":
            trns = cdata
        elif ctype == b"IDAT":
            idat_parts.append(cdata)
        elif ctype == b"IEND":
            seen_iend = True
            break
    if ihdr is None:
        raise ImageError("PNG missing IHDR")
    if not idat_parts or not seen_iend:
        raise ImageError("PNG missing IDAT/IEND")
    width, height, bit_depth, color_type, compression, filter_method, interlace = ihdr
    if width <= 0 or height <= 0:
        raise ImageError("invalid PNG dimensions")
    if compression != 0 or filter_method != 0:
        raise ImageError("unsupported PNG compression/filter method")
    if interlace != 0:
        raise ImageError("interlaced PNG is not supported (re-save without Adam7)")
    if bit_depth != 8:
        raise ImageError("unsupported PNG bit depth %d (only 8-bit supported)" % bit_depth)
    channels = {0: 1, 2: 3, 3: 1, 4: 2, 6: 4}.get(color_type)
    if channels is None:
        raise ImageError("unsupported PNG color type %d" % color_type)
    if color_type == 3 and palette is None:
        raise ImageError("indexed PNG missing PLTE")
    try:
        raw = zlib.decompress(b"".join(idat_parts))
    except zlib.error as exc:
        raise ImageError("PNG IDAT zlib decompression failed: %s" % exc) from exc
    bpp = channels
    scan = _unfilter_scanlines(raw, width, height, bpp)
    n = width * height
    alpha_composited = False

    if color_type == 2:
        rgb = scan
        if trns is not None:
            # Colour-key transparency (rare): composite keyed pixels over matte.
            tr, tg, tb = struct.unpack(">HHH", trns[:6])
            if (tr, tg, tb) != (0, 0, 0):
                out = bytearray(scan)
                mr, mg, mb = matte
                for i in range(n):
                    p = 3 * i
                    if scan[p] == (tr & 0xFF) and scan[p + 1] == (tg & 0xFF) and scan[p + 2] == (tb & 0xFF):
                        out[p] = mr
                        out[p + 1] = mg
                        out[p + 2] = mb
                rgb = bytes(out)
                alpha_composited = True
    elif color_type == 6:
        alpha = scan[3::4]
        if alpha.count(255) == n and min(alpha) == 255:
            out = bytearray(n * 3)
            out[0::3] = scan[0::4]
            out[1::3] = scan[1::4]
            out[2::3] = scan[2::4]
            rgb = bytes(out)
        else:
            rgb = _composite_rgba(scan, n, matte)
            alpha_composited = True
    elif color_type == 0:
        gray = scan
        out = bytearray(n * 3)
        out[0::3] = gray
        out[1::3] = gray
        out[2::3] = gray
        rgb = bytes(out)
    elif color_type == 4:
        alpha = scan[1::2]
        if alpha.count(255) == n and min(alpha) == 255:
            gray = scan[0::2]
            out = bytearray(n * 3)
            out[0::3] = gray
            out[1::3] = gray
            out[2::3] = gray
            rgb = bytes(out)
        else:
            rgb = _composite_gray_alpha(scan, n, matte)
            alpha_composited = True
    else:  # color_type == 3, palette
        assert palette is not None
        entries = len(palette) // 3
        if entries == 0 or entries > 256:
            raise ImageError("invalid PNG palette size")
        if trns is not None and any(a != 255 for a in trns):
            # Palette entries with alpha < 255 are composited over matte.
            pr = [palette[3 * i] for i in range(entries)]
            pg = [palette[3 * i + 1] for i in range(entries)]
            pb = [palette[3 * i + 2] for i in range(entries)]
            pa = [trns[i] if i < len(trns) else 255 for i in range(entries)]
            out = bytearray(n * 3)
            mr, mg, mb = matte
            for i in range(n):
                idx = scan[i]
                if idx >= entries:
                    raise ImageError("PNG palette index out of range")
                a = pa[idx]
                q = 3 * i
                if a == 255:
                    out[q] = pr[idx]
                    out[q + 1] = pg[idx]
                    out[q + 2] = pb[idx]
                else:
                    ia = 255 - a
                    out[q] = (pr[idx] * a + mr * ia + 127) // 255
                    out[q + 1] = (pg[idx] * a + mg * ia + 127) // 255
                    out[q + 2] = (pb[idx] * a + mb * ia + 127) // 255
            rgb = bytes(out)
            alpha_composited = True
        else:
            pr = [palette[3 * i] for i in range(entries)]
            pg = [palette[3 * i + 1] for i in range(entries)]
            pb = [palette[3 * i + 2] for i in range(entries)]
            if max(scan) >= entries:
                raise ImageError("PNG palette index out of range")
            out = bytearray(n * 3)
            out[0::3] = bytes(pr[i] for i in scan)
            out[1::3] = bytes(pg[i] for i in scan)
            out[2::3] = bytes(pb[i] for i in scan)
            rgb = bytes(out)

    meta: Dict[str, object] = {
        "format": "png",
        "width": width,
        "height": height,
        "source_color_type": color_type,
        "source_channels": channels,
        "alpha_composited": alpha_composited,
    }
    return width, height, rgb, meta


def encode_png(width: int, height: int, rgb: bytes, level: int = 6) -> bytes:
    """Deterministic RGB8 PNG encoder (filter type 0 rows, fixed zlib level)."""
    n = width * height * 3
    if len(rgb) != n:
        raise ImageError("encode_png: rgb length %d != %d" % (len(rgb), n))
    stride = width * 3
    raw = bytearray(height * (stride + 1))
    for y in range(height):
        dst = y * (stride + 1)
        raw[dst] = 0
        raw[dst + 1:dst + 1 + stride] = rgb[y * stride:(y + 1) * stride]
    compressed = zlib.compress(bytes(raw), level)

    def chunk(ctype: bytes, payload: bytes) -> bytes:
        return (
            struct.pack(">I", len(payload))
            + ctype
            + payload
            + struct.pack(">I", zlib.crc32(ctype + payload) & 0xFFFFFFFF)
        )

    ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    return PNG_SIGNATURE + chunk(b"IHDR", ihdr) + chunk(b"IDAT", compressed) + chunk(b"IEND", b"")


def decode_bmp(data: bytes, matte: Tuple[int, int, int] = (0, 0, 0)) -> Tuple[int, int, bytes, Dict[str, object]]:
    if len(data) < 54 or data[0:2] != b"BM":
        raise ImageError("not a BMP file")
    pixel_offset = struct.unpack("<I", data[10:14])[0]
    dib_size = struct.unpack("<I", data[14:18])[0]
    if dib_size < 40:
        raise ImageError("unsupported BMP DIB header")
    width, height_raw = struct.unpack("<ii", data[18:26])
    planes, bpp = struct.unpack("<HH", data[26:30])
    compression = struct.unpack("<I", data[30:34])[0]
    if planes != 1:
        raise ImageError("unsupported BMP planes")
    if bpp not in (24, 32):
        raise ImageError("unsupported BMP bit depth %d (24/32 only)" % bpp)
    if compression != 0:
        raise ImageError("compressed BMP is not supported")
    top_down = height_raw < 0
    height = abs(height_raw)
    if width <= 0 or height <= 0:
        raise ImageError("invalid BMP dimensions")
    bytes_pp = bpp // 8
    row_stride = ((width * bytes_pp + 3) // 4) * 4
    if pixel_offset + row_stride * height > len(data):
        raise ImageError("truncated BMP pixel data")
    out = bytearray(width * height * 3)
    alpha_seen = False
    mr, mg, mb = matte
    for y in range(height):
        src_y = y if top_down else (height - 1 - y)
        row = data[pixel_offset + src_y * row_stride:pixel_offset + (src_y + 1) * row_stride]
        base = y * width * 3
        if bpp == 24:
            for x in range(width):
                p = 3 * x
                q = base + 3 * x
                out[q] = row[p + 2]
                out[q + 1] = row[p + 1]
                out[q + 2] = row[p]
        else:
            for x in range(width):
                p = 4 * x
                q = base + 3 * x
                a = row[p + 3]
                if a == 255:
                    out[q] = row[p + 2]
                    out[q + 1] = row[p + 1]
                    out[q + 2] = row[p]
                else:
                    alpha_seen = True
                    ia = 255 - a
                    out[q] = (row[p + 2] * a + mr * ia + 127) // 255
                    out[q + 1] = (row[p + 1] * a + mg * ia + 127) // 255
                    out[q + 2] = (row[p] * a + mb * ia + 127) // 255
    meta: Dict[str, object] = {
        "format": "bmp",
        "width": width,
        "height": height,
        "source_color_type": 2,
        "source_channels": bytes_pp,
        "alpha_composited": alpha_seen,
    }
    return width, height, bytes(out), meta


def decode_ppm(data: bytes) -> Tuple[int, int, bytes, Dict[str, object]]:
    if not data.startswith(b"P6"):
        raise ImageError("not a binary PPM (P6) file")
    pos = 2
    tokens: List[int] = []
    n = len(data)
    while len(tokens) < 3:
        while pos < n and data[pos] in b" \t\r\n":
            pos += 1
        if pos < n and data[pos:pos + 1] == b"#":
            while pos < n and data[pos] not in b"\r\n":
                pos += 1
            continue
        start = pos
        while pos < n and data[pos] not in b" \t\r\n":
            pos += 1
        if start == pos:
            raise ImageError("malformed PPM header")
        tokens.append(int(data[start:pos]))
    width, height, maxval = tokens
    if maxval != 255:
        raise ImageError("unsupported PPM maxval %d (255 only)" % maxval)
    pos += 1  # single whitespace after maxval
    payload = data[pos:pos + width * height * 3]
    if len(payload) != width * height * 3:
        raise ImageError("truncated PPM pixel data")
    meta: Dict[str, object] = {
        "format": "ppm",
        "width": width,
        "height": height,
        "source_color_type": 2,
        "source_channels": 3,
        "alpha_composited": False,
    }
    return width, height, bytes(payload), meta


def decode_image_bytes(data: bytes, matte: Tuple[int, int, int] = (0, 0, 0)) -> Tuple[int, int, bytes, Dict[str, object]]:
    if data.startswith(PNG_SIGNATURE):
        return decode_png(data, matte)
    if data[:2] == b"BM":
        return decode_bmp(data, matte)
    if data[:2] == b"P6":
        return decode_ppm(data)
    if data[:2] == b"\xff\xd8":
        try:
            from PIL import Image  # type: ignore
        except ImportError as exc:
            raise ImageError(
                "JPEG decoding requires Pillow (pip install pillow); "
                "convert to PNG or use a PNG screenshot"
            ) from exc
        import io

        with Image.open(io.BytesIO(data)) as im:
            im = im.convert("RGB")
            w, h = im.size
            meta: Dict[str, object] = {
                "format": "jpeg",
                "width": w,
                "height": h,
                "source_color_type": 2,
                "source_channels": 3,
                "alpha_composited": False,
            }
            return w, h, im.tobytes(), meta
    raise ImageError("unrecognised image format (supported: PNG, BMP, PPM, optional JPEG)")


def decode_image(path: str, matte: Tuple[int, int, int] = (0, 0, 0)) -> Tuple[int, int, bytes, Dict[str, object]]:
    with open(path, "rb") as f:
        data = f.read()
    return decode_image_bytes(data, matte)


# ---------------------------------------------------------------------------
# Resampling
# ---------------------------------------------------------------------------


def axis_taps(src: int, dst: int) -> List[List[Tuple[int, float]]]:
    """Return (source_index, weight) taps for resampling one axis.

    Downscaling uses exact area (box) coverage; upscaling uses pixel-centre
    bilinear interpolation with clamped edges.  Weights for every destination
    index sum to 1.0.
    """
    if src <= 0 or dst <= 0:
        raise ImageError("invalid resize dimensions")
    taps: List[List[Tuple[int, float]]] = []
    if dst == src:
        return [[(i, 1.0)] for i in range(dst)]
    if dst < src:
        scale = src / float(dst)
        for i in range(dst):
            lo = i * scale
            hi = (i + 1) * scale
            j0 = int(math.floor(lo))
            j1 = int(math.ceil(hi))
            if j1 > src:
                j1 = src
            row: List[Tuple[int, float]] = []
            total = 0.0
            for j in range(j0, j1):
                overlap = min(hi, j + 1.0) - max(lo, float(j))
                if overlap > 1e-12:
                    row.append((j, overlap))
                    total += overlap
            inv = 1.0 / total
            taps.append([(j, w * inv) for j, w in row])
    else:
        scale = src / float(dst)
        for i in range(dst):
            center = (i + 0.5) * scale - 0.5
            if center < 0.0:
                center = 0.0
            if center > src - 1.0:
                center = src - 1.0
            j0 = int(math.floor(center))
            if j0 >= src - 1:
                taps.append([(src - 1, 1.0)])
                continue
            frac = center - j0
            if frac <= 0.0:
                taps.append([(j0, 1.0)])
            else:
                taps.append([(j0, 1.0 - frac), (j0 + 1, frac)])
    return taps


def _downscale_2x(rgb: bytes, sw: int, sh: int) -> bytes:
    """Exact 2x area (box) downscale; bit-identical to the general tap path."""
    dw = sw // 2
    dh = sh // 2
    out = bytearray(dw * dh * 3)
    stride = sw * 3
    dst_stride = dw * 3
    for y in range(dh):
        r0 = (2 * y) * stride
        r1 = r0 + stride
        q = y * dst_stride
        for x in range(dw):
            p0 = r0 + 6 * x
            p1 = r1 + 6 * x
            # 2x2 RGB block: (sum + 2) // 4 == int(sum / 4 + 0.5).
            out[q] = (rgb[p0] + rgb[p0 + 3] + rgb[p1] + rgb[p1 + 3] + 2) >> 2
            out[q + 1] = (rgb[p0 + 1] + rgb[p0 + 4] + rgb[p1 + 1] + rgb[p1 + 4] + 2) >> 2
            out[q + 2] = (rgb[p0 + 2] + rgb[p0 + 5] + rgb[p1 + 2] + rgb[p1 + 5] + 2) >> 2
            q += 3
    return bytes(out)


def _downscale_3_2(rgb: bytes, sw: int, sh: int) -> bytes:
    """Exact 3:2 area (box) downscale (e.g. 1920x1080 -> 1280x720).

    Every destination span covers 1.5 source pixels: even outputs weight
    (2/3, 1/3) and odd outputs (1/3, 2/3).  Integer numerators keep the result
    bit-identical to the general float tap path (which only ever sees thirds,
    so no rounding boundary is ambiguous).
    """
    dw = (sw * 2) // 3
    dh = (sh * 2) // 3
    # Horizontal pass: integer numerator over 3 for each channel.
    tmp = [0] * (dw * sh * 3)
    src_stride = sw * 3
    dst_stride = dw * 3
    for y in range(sh):
        rb = y * src_stride
        ob = y * dst_stride
        for k in range(dw // 2):
            # even output 2k <- src 3k (2/3) + 3k+1 (1/3)
            p = rb + 9 * k
            q = ob + 6 * k
            tmp[q] = 2 * rgb[p] + rgb[p + 3]
            tmp[q + 1] = 2 * rgb[p + 1] + rgb[p + 4]
            tmp[q + 2] = 2 * rgb[p + 2] + rgb[p + 5]
            # odd output 2k+1 <- src 3k+1 (1/3) + 3k+2 (2/3)
            tmp[q + 3] = rgb[p + 3] + 2 * rgb[p + 6]
            tmp[q + 4] = rgb[p + 4] + 2 * rgb[p + 7]
            tmp[q + 5] = rgb[p + 5] + 2 * rgb[p + 8]
    out = bytearray(dw * dh * 3)
    row_n = dst_stride
    for m in range(dh // 2):
        r0 = (3 * m) * row_n
        r1 = r0 + row_n
        q = (2 * m) * dst_stride
        # even output row 2m <- row0 (2/3) + row1 (1/3)
        for i in range(dst_stride):
            out[q + i] = (2 * (2 * tmp[r0 + i] + tmp[r1 + i]) + 9) // 18
        q2 = q + dst_stride
        # odd output row 2m+1 <- row1 (1/3) + row2 (2/3)
        r2 = r1 + row_n
        for i in range(dst_stride):
            out[q2 + i] = (2 * (tmp[r1 + i] + 2 * tmp[r2 + i]) + 9) // 18
    return bytes(out)


def resize_rgb(rgb: bytes, sw: int, sh: int, dw: int, dh: int) -> bytes:
    """Separable resample of RGB8 bytes; area for downscale, bilinear for upscale."""
    if sw == dw and sh == dh:
        return rgb
    if len(rgb) != sw * sh * 3:
        raise ImageError("resize_rgb: input length mismatch")
    if dw * 2 == sw and dh * 2 == sh:
        return _downscale_2x(rgb, sw, sh)
    if dw * 3 == sw * 2 and dh * 3 == sh * 2 and dw % 2 == 0 and dh % 2 == 0:
        return _downscale_3_2(rgb, sw, sh)
    xt = axis_taps(sw, dw)
    yt = axis_taps(sh, dh)
    # Horizontal pass into float buffer (array('d') for deterministic accumulation).
    tmp = array("d", [0.0]) * (dw * sh * 3)
    src = rgb
    for y in range(sh):
        row_base = y * sw * 3
        out_base = y * dw * 3
        for x in range(dw):
            taps = xt[x]
            r = 0.0
            g = 0.0
            b = 0.0
            for j, w in taps:
                p = row_base + j * 3
                r += src[p] * w
                g += src[p + 1] * w
                b += src[p + 2] * w
            q = out_base + x * 3
            tmp[q] = r
            tmp[q + 1] = g
            tmp[q + 2] = b
    # Vertical pass to RGB8.
    out = bytearray(dw * dh * 3)
    row_floats = dw * 3
    for y in range(dh):
        taps = yt[y]
        out_base = y * row_floats
        for x in range(dw):
            r = 0.0
            g = 0.0
            b = 0.0
            for j, w in taps:
                p = j * row_floats + x * 3
                r += tmp[p] * w
                g += tmp[p + 1] * w
                b += tmp[p + 2] * w
            q = out_base + x * 3
            ri = int(r + 0.5)
            gi = int(g + 0.5)
            bi = int(b + 0.5)
            out[q] = 0 if ri < 0 else (255 if ri > 255 else ri)
            out[q + 1] = 0 if gi < 0 else (255 if gi > 255 else gi)
            out[q + 2] = 0 if bi < 0 else (255 if bi > 255 else bi)
    return bytes(out)


def fit_contain(
    rgb: bytes, sw: int, sh: int, dw: int, dh: int, matte: Tuple[int, int, int] = (0, 0, 0)
) -> bytes:
    """Preserve aspect ratio: scale to fit inside (dw, dh) and centre on matte."""
    if sw <= 0 or sh <= 0 or dw <= 0 or dh <= 0:
        raise ImageError("invalid fit_contain dimensions")
    scale = min(dw / float(sw), dh / float(sh))
    tw = max(1, min(dw, int(round(sw * scale))))
    th = max(1, min(dh, int(round(sh * scale))))
    scaled = resize_rgb(rgb, sw, sh, tw, th)
    if tw == dw and th == dh:
        return scaled
    out = bytearray(bytes(matte) * (dw * dh))
    ox = (dw - tw) // 2
    oy = (dh - th) // 2
    for y in range(th):
        src_row = y * tw * 3
        dst_row = ((oy + y) * dw + ox) * 3
        out[dst_row:dst_row + tw * 3] = scaled[src_row:src_row + tw * 3]
    return bytes(out)

def blur_binomial3_rgb(rgb: bytes, w: int, h: int) -> bytes:
    """Separable [1,2,1]/4 binomial low-pass on RGB8 bytes (edge clamped).

    Used by the comparator as an identical prefilter on both frames so mild
    GPU/filter/anti-aliasing differences do not dominate structural metrics.
    """
    n = w * h
    tmp = [0] * (n * 3)
    for y in range(h):
        row = y * w * 3
        for x in range(w):
            p = row + x * 3
            pl = row + (x - 1 if x > 0 else 0) * 3
            pr = row + (x + 1 if x < w - 1 else w - 1) * 3
            tmp[p] = (rgb[pl] + 2 * rgb[p] + rgb[pr] + 2) >> 2
            tmp[p + 1] = (rgb[pl + 1] + 2 * rgb[p + 1] + rgb[pr + 1] + 2) >> 2
            tmp[p + 2] = (rgb[pl + 2] + 2 * rgb[p + 2] + rgb[pr + 2] + 2) >> 2
    out = bytearray(n * 3)
    for y in range(h):
        ru = (y - 1 if y > 0 else 0) * w * 3
        rc = y * w * 3
        rd = (y + 1 if y < h - 1 else h - 1) * w * 3
        for x3 in range(0, w * 3, 3):
            out[rc + x3] = (tmp[ru + x3] + 2 * tmp[rc + x3] + tmp[rd + x3] + 2) >> 2
            out[rc + x3 + 1] = (tmp[ru + x3 + 1] + 2 * tmp[rc + x3 + 1] + tmp[rd + x3 + 1] + 2) >> 2
            out[rc + x3 + 2] = (tmp[ru + x3 + 2] + 2 * tmp[rc + x3 + 2] + tmp[rd + x3 + 2] + 2) >> 2
    return bytes(out)
