#include <stdint.h>
#include <string.h>
#include <stdbool.h>
#include <stdlib.h>
#include "gnm_texture.h"
#include "gnm_dataformat.h"
#include "platform.h"
#include "gpuaddr.h"

#define PROBE_BASE_ADDR 0x10000000u

typedef struct {
    uint32_t ok;
    uint32_t err;
    uint32_t tilemode;
    uint32_t sitilemode;
    uint32_t pitch, height, depth, surfacesize;
    uint32_t basealign, pitchalign, heightalign, blockwidth, blockheight;
    uint32_t arraymode, banks, bankwidth, bankheight, macroaspect, tilesplit, pipecfg;
    uint32_t swizzle;
    uint64_t offset, size_off;
} ProbeMip;

typedef struct {
    uint32_t ok, err_rc, calc_rc;
    uint32_t format_asuint, surfacefmt, chantype, chanx, chany, chanz, chanw;
    uint32_t bitsperfrag, bytesperelem, blockw, blockh;
    uint32_t width, height, depth, mips, numslices, numfrags;
    uint32_t tilingindex, pitch, pow2pad, type, baselevel, lastlevel;
    uint64_t size;
    uint32_t align;
    uint32_t desc[8];
    ProbeMip mip[16];
} ProbeTexture;

static GnmDataFormat mkdf(uint32_t sf, uint32_t ct, uint32_t x, uint32_t y, uint32_t z, uint32_t w) {
    GnmDataFormat f; f.asuint = 0;
    f.surfacefmt = sf; f.chantype = ct; f.chanx = x; f.chany = y; f.chanz = z; f.chanw = w;
    return f;
}

static int fmt_from_name(const char* name, int srgb, GnmDataFormat* out) {
    if (!strcmp(name, "bc1")) *out = srgb ? GNM_FMT_BC1_SRGB : GNM_FMT_BC1_UNORM;
    else if (!strcmp(name, "bc3")) *out = srgb ? mkdf(GNM_IMG_DATA_FORMAT_BC3, GNM_IMG_NUM_FORMAT_SRGB, GNM_CHAN_X, GNM_CHAN_Y, GNM_CHAN_Z, GNM_CHAN_W) : GNM_FMT_BC3_UNORM;
    else if (!strcmp(name, "bc4")) *out = mkdf(GNM_IMG_DATA_FORMAT_BC4, GNM_IMG_NUM_FORMAT_UNORM, GNM_CHAN_X, GNM_CHAN_CONSTANT0, GNM_CHAN_CONSTANT0, GNM_CHAN_CONSTANT1);
    else if (!strcmp(name, "bc5")) *out = mkdf(GNM_IMG_DATA_FORMAT_BC5, GNM_IMG_NUM_FORMAT_UNORM, GNM_CHAN_X, GNM_CHAN_Y, GNM_CHAN_CONSTANT0, GNM_CHAN_CONSTANT1);
    else if (!strcmp(name, "bc7")) *out = srgb ? GNM_FMT_BC7_SRGB : GNM_FMT_BC7_UNORM;
    else if (!strcmp(name, "rgba8")) *out = srgb ? GNM_FMT_R8G8B8A8_SRGB : GNM_FMT_R8G8B8A8_UNORM;
    else if (!strcmp(name, "bgra8")) *out = srgb ? GNM_FMT_B8G8R8A8_SRGB : GNM_FMT_B8G8R8A8_UNORM;
    else if (!strcmp(name, "r8")) *out = GNM_FMT_R8_UNORM;
    else return -1;
    return 0;
}

static uint32_t tight_mip_bytes(const char* name, uint32_t w, uint32_t h) {
    uint32_t bw = (w + 3) / 4, bh = (h + 3) / 4;
    if (!strcmp(name, "bc1") || !strcmp(name, "bc4")) return bw * bh * 8;
    if (!strcmp(name, "bc3") || !strcmp(name, "bc5") || !strcmp(name, "bc7")) return bw * bh * 16;
    if (!strcmp(name, "rgba8") || !strcmp(name, "bgra8")) return w * h * 4;
    if (!strcmp(name, "r8")) return w * h;
    return 0;
}

static int create_tex(const char* name, int srgb, uint32_t w, uint32_t h, uint32_t mips,
                      uint32_t tm, uint32_t nf, uint32_t pitch_in, GnmTexture* tex, GnmDataFormat* outfmt) {
    GnmDataFormat fmt;
    if (fmt_from_name(name, srgb, &fmt)) return -1;
    if (outfmt) *outfmt = fmt;
    sceGnmPlatInit(NULL);
    GnmTextureCreateInfo ci;
    memset(&ci, 0, sizeof(ci));
    ci.format = fmt;
    ci.texturetype = GNM_TEXTURE_2D;
    ci.width = w; ci.height = h; ci.depth = 1; ci.pitch = pitch_in;
    ci.nummiplevels = mips; ci.numslices = 1; ci.numfragments = nf;
    ci.tilemodehint = (GnmTileMode)tm;
    ci.mingpumode = GNM_GPU_BASE;
    memset(tex, 0, sizeof(*tex));
    GnmError e = sceGnmCreateTexture(tex, &ci);
    if (e != GNM_ERROR_OK) return -100 - (int)e;
    sceGnmTexSetBaseAddress(tex, (void*)(uintptr_t)PROBE_BASE_ADDR);
    return 0;
}

__declspec(dllexport) int gnm_probe_texture2(
    const char* fmt_name, int srgb, uint32_t w, uint32_t h, uint32_t mips,
    uint32_t tm, uint32_t nf, uint32_t pitch_in, ProbeTexture* out
) {
    memset(out, 0, sizeof(*out));
    GnmDataFormat fmt;
    if (fmt_from_name(fmt_name, srgb, &fmt)) return -1;
    out->format_asuint = fmt.asuint;
    out->surfacefmt = fmt.surfacefmt; out->chantype = fmt.chantype;
    out->chanx = fmt.chanx; out->chany = fmt.chany; out->chanz = fmt.chanz; out->chanw = fmt.chanw;
    uint32_t tbe = sceGnmDfGetTotalBitsPerElement(fmt);
    uint32_t tpe = sceGnmDfGetTexelsPerElement(fmt);
    out->bitsperfrag = tbe / tpe;
    out->bytesperelem = sceGnmDfGetTotalBytesPerElement(fmt);
    out->blockw = tpe > 1 ? 4 : 1;
    out->blockh = tpe > 1 ? 4 : 1;
    out->width = w; out->height = h; out->depth = 1; out->mips = mips;
    out->numslices = 1; out->numfrags = 1;

    GnmTexture tex;
    int rc = create_tex(fmt_name, srgb, w, h, mips, tm, nf, pitch_in, &tex, NULL);
    if (rc != 0) { out->ok = 0; out->err_rc = (uint32_t)(-rc); return rc; }
    out->ok = 1;
    out->tilingindex = tex.tilingindex; out->pitch = sceGnmTexGetPitch(&tex);
    out->pow2pad = tex.pow2pad; out->type = tex.type;
    out->baselevel = tex.baselevel; out->lastlevel = tex.lastlevel;
    uint32_t dwords[8]; memcpy(dwords, &tex, 32);
    for (int i = 0; i < 8; i++) out->desc[i] = dwords[i];

    uint64_t size = 0; uint32_t align = 0;
    GnmError ce = sceGnmTexCalcByteSize(&size, &align, &tex);
    out->calc_rc = (uint32_t)ce;
    if (ce != GNM_ERROR_OK) return -200 - (int)ce;
    out->size = size; out->align = align;

    GpaTextureInfo info = sceGnmTexBuildInfo(&tex);
    for (uint32_t i = 0; i < mips && i < 16; i++) {
        ProbeMip* mi = &out->mip[i];
        GpaTilingParams tp; memset(&tp, 0, sizeof(tp));
        GpaError e1 = sceGpaTpInit(&tp, &info, i, 0);
        if (e1 != GPA_ERR_OK) { mi->ok = 0; mi->err = 0x10000u | (uint32_t)e1; continue; }
        GpaSurfaceInfo si; memset(&si, 0, sizeof(si));
        GpaError e2 = sceGpaComputeSurfaceInfo(&si, &tp);
        if (e2 != GPA_ERR_OK) { mi->ok = 0; mi->err = 0x20000u | (uint32_t)e2; continue; }
        mi->ok = 1;
        mi->tilemode = (uint32_t)tp.tilemode;
        mi->sitilemode = (uint32_t)si.tilemode;
        mi->pitch = si.pitch; mi->height = si.height; mi->depth = si.depth;
        mi->surfacesize = (uint32_t)si.surfacesize;
        mi->basealign = si.basealign; mi->pitchalign = si.pitchalign; mi->heightalign = si.heightalign;
        mi->blockwidth = si.blockwidth; mi->blockheight = si.blockheight;
        mi->arraymode = si.tileinfo.arraymode; mi->banks = si.tileinfo.banks;
        mi->bankwidth = si.tileinfo.bankwidth; mi->bankheight = si.tileinfo.bankheight;
        mi->macroaspect = si.tileinfo.macroaspectratio; mi->tilesplit = si.tileinfo.tilesplit;
        mi->pipecfg = si.tileinfo.pipeconfig;
        uint32_t sw = 0;
        sceGpaComputeBaseSwizzle(&sw, tp.tilemode, 0, tp.bitsperfrag, tp.numfragsperpixel, tp.mingpumode);
        mi->swizzle = sw;
        uint64_t soff = 0, ssz = 0;
        GpaError e3 = sceGpaComputeSurfaceSizeOffset(&ssz, &soff, &info, i, 0);
        if (e3 != GPA_ERR_OK) { mi->err = 0x30000u | (uint32_t)e3; }
        mi->offset = soff; mi->size_off = ssz;
    }
    return 0;
}

static int tile_one_mip(
    const char* name, int srgb, const GnmTexture* tex, const GpaTextureInfo* dti,
    uint32_t w, uint32_t h, uint32_t mip,
    const uint8_t* in, size_t inlen, uint8_t* out, size_t outlen, uint64_t* off_out, uint64_t* sz_out,
    int direction /* 0 = tight linear -> tiled; 1 = tiled -> tight linear */
) {
    GnmDataFormat fmt;
    if (fmt_from_name(name, srgb, &fmt)) return -1;
    uint32_t tbe = sceGnmDfGetTotalBitsPerElement(fmt);
    uint32_t tpe = sceGnmDfGetTexelsPerElement(fmt);
    uint32_t mw = w >> mip; if (mw < 1) mw = 1;
    uint32_t mh = h >> mip; if (mh < 1) mh = 1;
    uint64_t tight_size = tight_mip_bytes(name, mw, mh);
    if (inlen < tight_size) return -2;

    GpaTilingParams dst_tp; memset(&dst_tp, 0, sizeof(dst_tp));
    GpaError gerr = sceGpaTpInit(&dst_tp, dti, mip, 0);
    if (gerr != GPA_ERR_OK) return -10 - (int)gerr;
    uint64_t ssz = 0, soff = 0;
    gerr = sceGpaComputeSurfaceSizeOffset(&ssz, &soff, dti, mip, 0);
    if (gerr != GPA_ERR_OK) return -20 - (int)gerr;

    GpaTilingParams lin_tp; memset(&lin_tp, 0, sizeof(lin_tp));
    lin_tp.tilemode = GNM_TM_DISPLAY_LINEAR_GENERAL;
    lin_tp.mingpumode = GNM_GPU_BASE;
    lin_tp.linearwidth = mw; lin_tp.linearheight = mh; lin_tp.lineardepth = 1;
    lin_tp.numfragsperpixel = 1; lin_tp.basetiledpitch = 0;
    lin_tp.miplevel = 0; lin_tp.arrayslice = 0;
    lin_tp.bitsperfrag = tbe / tpe;
    lin_tp.isblockcompressed = tpe > 1;

    GpaSurfaceRegion region; memset(&region, 0, sizeof(region));
    region.front = 0; region.back = 1;
    if (tpe > 1) {
        region.left = 0; region.top = 0;
        region.right = (mw + 3) / 4;
        region.bottom = (mh + 3) / 4;
    } else {
        region.left = 0; region.top = 0;
        region.right = mw; region.bottom = mh;
    }

    const GpaTilingParams* srctp;
    const GpaTilingParams* dsttp;
    const uint8_t* src; size_t slen;
    uint8_t* dst; size_t dlen;
    uint64_t* off_out_p;
    if (direction == 0) {
        srctp = &lin_tp; dsttp = &dst_tp;
        src = in; slen = tight_size;
        dst = out + soff; dlen = ssz;
    } else {
        srctp = &dst_tp; dsttp = &lin_tp;
        src = in + soff; slen = ssz;
        dst = out; dlen = tight_size;
    }
    if (direction == 0 && outlen < soff + ssz) return -30;
    if (direction == 1 && (inlen < soff + ssz || outlen < tight_size)) return -31;
    gerr = sceGpaTileSurfaceRegion(dst, dlen, src, slen, srctp, dsttp, &region);
    if (off_out) *off_out = (direction == 0) ? soff : 0;
    if (sz_out) *sz_out = (direction == 0) ? ssz : tight_size;
    if (off_out_p) (void)off_out_p;
    return (int)gerr;
}

__declspec(dllexport) int gnm_tile_tight(
    const char* fmt_name, int srgb, uint32_t w, uint32_t h, uint32_t mips,
    uint32_t tm, uint32_t nf, uint32_t pitch_in,
    const uint8_t* inbuf, size_t inlen, uint8_t* outbuf, size_t outlen
) {
    GnmTexture tex;
    int rc = create_tex(fmt_name, srgb, w, h, mips, tm, nf, pitch_in, &tex, NULL);
    if (rc != 0) return rc;
    uint64_t total = 0; uint32_t align = 0;
    GnmError ce = sceGnmTexCalcByteSize(&total, &align, &tex);
    if (ce != GNM_ERROR_OK) return -200 - (int)ce;
    if (outlen < total) return -40;
    memset(outbuf, 0, (size_t)total);
    GpaTextureInfo info = sceGnmTexBuildInfo(&tex);
    uint64_t tight_off = 0;
    for (uint32_t m = 0; m < mips; m++) {
        uint32_t mw = w >> m; if (mw < 1) mw = 1;
        uint32_t mh = h >> m; if (mh < 1) mh = 1;
        uint64_t tsz = tight_mip_bytes(fmt_name, mw, mh);
        if (tight_off + tsz > inlen) return -41;
        rc = tile_one_mip(fmt_name, srgb, &tex, &info, w, h, m, inbuf + tight_off, (size_t)tsz,
                          outbuf, (size_t)total, NULL, NULL, 0);
        if (rc != 0) return -50 - (m * 1000) + rc;
        tight_off += tsz;
    }
    return 0;
}

__declspec(dllexport) int gnm_detile_tight(
    const char* fmt_name, int srgb, uint32_t w, uint32_t h, uint32_t mips,
    uint32_t tm, uint32_t nf, uint32_t pitch_in,
    const uint8_t* inbuf, size_t inlen, uint8_t* outbuf, size_t outlen
) {
    GnmTexture tex;
    int rc = create_tex(fmt_name, srgb, w, h, mips, tm, nf, pitch_in, &tex, NULL);
    if (rc != 0) return rc;
    uint64_t total = 0; uint32_t align = 0;
    GnmError ce = sceGnmTexCalcByteSize(&total, &align, &tex);
    if (ce != GNM_ERROR_OK) return -200 - (int)ce;
    if (inlen < total) return -40;
    GpaTextureInfo info = sceGnmTexBuildInfo(&tex);
    uint64_t tight_off = 0;
    for (uint32_t m = 0; m < mips; m++) {
        uint32_t mw = w >> m; if (mw < 1) mw = 1;
        uint32_t mh = h >> m; if (mh < 1) mh = 1;
        uint64_t tsz = tight_mip_bytes(fmt_name, mw, mh);
        if (tight_off + tsz > outlen) return -41;
        rc = tile_one_mip(fmt_name, srgb, &tex, &info, w, h, m, inbuf, (size_t)total,
                          outbuf + tight_off, (size_t)tsz, NULL, NULL, 1);
        if (rc != 0) return -60 - (m * 1000) + rc;
        tight_off += tsz;
    }
    return 0;
}

