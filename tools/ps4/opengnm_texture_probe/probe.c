/*
 * OpenGNM host probe for PS4 GNM texture layout geometry (task p24).
 *
 * Built against a pinned OpenGNM checkout (commit
 * 4b295ca54c82c83acf308d1c646a2dfa9ae57350) with surface_bcn_fix.patch applied
 * to src/gpuaddr/surface.c. See README.md for provenance and attribution.
 *
 * For each of the 49 cases (all 8 runtime formats, sRGB/linear, odd/block-edge
 * dimensions, single and multi-mip chains up to 12 levels) this probe:
 *   1. asks OpenGNM to create the GNM texture (GNM_TM_THIN_1D_THIN 2D),
 *   2. reads the raw 8-word GnmTexture descriptor,
 *   3. computes total size/alignment (sceGnmTexCalcByteSize) and per-mip
 *      offset/size (sceGpaComputeSurfaceSizeOffset) + pitch/height
 *      (sceGpaComputeSurfaceInfo), checking mips are back-to-back and sum to
 *      the total,
 *   4. fills each mip's tight buffer with a deterministic byte pattern and
 *      tiles it with sceGpaTileSurface, then untiles it back and verifies the
 *      round-trip is byte-exact,
 *   5. prints one tab-separated row matching
 *      tests/render/fixtures/ps4_gnm_texture_golden.tsv (24 columns, LF).
 *
 * The 24th column ("rt") is 1 only when every round-trip check passed.
 */
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "gnm_types.h"
#include "gnm_dataformat.h"
#include "gnm_texture.h"
#include "gpuaddr.h"
#include "platform.h"

typedef struct {
    const char* name;
    uint32_t surfacefmt;
    uint32_t chanx, chany, chanz, chanw;
    uint32_t bits;
    uint32_t block;
    uint32_t blockbytes;
} FmtDef;

static const FmtDef g_fmts[] = {
    {"rgba8", 0x0a, 4, 5, 6, 7, 32, 0, 4},
    {"bgra8", 0x0a, 6, 5, 4, 7, 32, 0, 4},
    {"r8",    0x01, 4, 0, 0, 1,  8, 0, 1},
    {"bc1",   0x23, 4, 5, 6, 7,  4, 1, 8},
    {"bc3",   0x25, 4, 5, 6, 7,  8, 1, 16},
    {"bc4",   0x26, 4, 0, 0, 1,  4, 1, 8},
    {"bc5",   0x27, 4, 5, 0, 1,  8, 1, 16},
    {"bc7",   0x29, 4, 5, 6, 7,  8, 1, 16},
};

typedef struct {
    const char* fmt;
    uint32_t srgb, w, h, mips;
} Case;

static const Case g_cases[] = {
    {"rgba8", 0, 256, 256, 1},   {"rgba8", 1, 300, 200, 1},
    {"rgba8", 0, 1, 1, 1},       {"rgba8", 0, 17, 9, 5},
    {"rgba8", 0, 300, 200, 9},   {"rgba8", 0, 1024, 1024, 11},
    {"rgba8", 1, 64, 64, 1},
    {"bgra8", 0, 300, 200, 1},   {"bgra8", 1, 512, 1, 10},
    {"bgra8", 0, 1920, 1080, 1}, {"bgra8", 1, 64, 64, 1},
    {"r8", 0, 13, 13, 1},        {"r8", 0, 1024, 1024, 11},
    {"r8", 0, 512, 1, 10},       {"r8", 0, 1, 1, 1},
    {"r8", 0, 7, 7, 3},
    {"bc1", 0, 7, 5, 1},         {"bc1", 1, 16, 16, 5},
    {"bc1", 0, 256, 256, 9},     {"bc1", 1, 1920, 1080, 1},
    {"bc1", 0, 1, 1, 1},         {"bc1", 1, 33, 17, 4},
    {"bc1", 0, 64, 64, 1},
    {"bc3", 0, 500, 500, 1},     {"bc3", 1, 500, 500, 9},
    {"bc3", 0, 1, 1, 1},         {"bc3", 1, 1920, 1080, 1},
    {"bc3", 0, 3840, 2160, 1},   {"bc3", 1, 3840, 2160, 1},
    {"bc3", 1, 512, 512, 10},    {"bc3", 0, 12, 20, 1},
    {"bc4", 0, 64, 64, 1},       {"bc4", 0, 13, 7, 1},
    {"bc4", 0, 128, 128, 8},     {"bc4", 0, 1, 1, 1},
    {"bc5", 0, 300, 200, 1},     {"bc5", 0, 300, 200, 9},
    {"bc5", 0, 1, 1, 1},         {"bc5", 0, 64, 64, 7},
    {"bc7", 1, 940, 164, 1},     {"bc7", 0, 124, 80, 1},
    {"bc7", 1, 1024, 1024, 11},  {"bc7", 1, 128, 128, 8},
    {"bc7", 1, 2220, 4312, 1},   {"bc7", 1, 4, 4, 3},
    {"bc7", 0, 64, 64, 1},       {"bc7", 1, 33, 17, 4},
    {"bc7", 1, 2048, 2048, 12},  {"bc7", 1, 1, 1, 1},
};

static const FmtDef* find_fmt(const char* name) {
    size_t count = sizeof(g_fmts) / sizeof(g_fmts[0]);
    for (size_t i = 0; i < count; ++i) {
        if (strcmp(g_fmts[i].name, name) == 0) {
            return &g_fmts[i];
        }
    }
    return NULL;
}

static uint8_t pattern_byte(uint32_t k) {
    uint32_t x = k * 2654435761u + 0x9e3779b9u;
    x ^= x >> 15;
    x *= 2246822519u;
    x ^= x >> 13;
    return (uint8_t)(x & 0xffu);
}

int main(void) {
    sceGnmPlatInit(NULL);
    printf("format\tsrgb\twidth\theight\tmips\talign\tpitch_px\ttotal\tdataformat\t"
           "desc0\tdesc1\tdesc2\tdesc3\tdesc4\tdesc5\tdesc6\tdesc7\t"
           "mip_offsets\tmip_sizes\tmip_pitch\tmip_height\t"
           "tight_fnv\ttiled_fnv\trt\n");
    const size_t case_count = sizeof(g_cases) / sizeof(g_cases[0]);
    for (size_t ci = 0; ci < case_count; ++ci) {
        const Case* c = &g_cases[ci];
        const FmtDef* f = find_fmt(c->fmt);
        if (!f) {
            fprintf(stderr, "bad fmt %s\n", c->fmt);
            return 1;
        }
        GnmDataFormat fmt = GNM_DATA_FORMAT_INIT(
            f->surfacefmt,
            c->srgb ? GNM_IMG_NUM_FORMAT_SRGB : GNM_IMG_NUM_FORMAT_UNORM,
            f->chanx, f->chany, f->chanz, f->chanw);
        GnmTextureCreateInfo info;
        memset(&info, 0, sizeof(info));
        info.format = fmt;
        info.texturetype = GNM_TEXTURE_2D;
        info.width = c->w;
        info.height = c->h;
        info.depth = 1;
        info.pitch = c->w;
        info.nummiplevels = c->mips;
        info.numslices = 1;
        info.numfragments = 0;
        info.tilemodehint = GNM_TM_THIN_1D_THIN;
        info.mingpumode = GNM_GPU_BASE;

        GnmTexture tex;
        memset(&tex, 0, sizeof(tex));
        GnmError ce = sceGnmCreateTexture(&tex, &info);
        if (ce) {
            fprintf(stderr, "create failed %s %ux%u: %d\n", c->fmt, c->w, c->h, (int)ce);
            return 1;
        }
        uint64_t total = 0;
        uint32_t align = 0;
        GnmError e2 = sceGnmTexCalcByteSize(&total, &align, &tex);
        if (e2) {
            fprintf(stderr, "calc failed: %d\n", (int)e2);
            return 1;
        }
        GpaTextureInfo ti = sceGnmTexBuildInfo(&tex);
        const uint32_t* words = (const uint32_t*)&tex;

        uint8_t* tiled = (uint8_t*)calloc(1, (size_t)total);
        if (!tiled) {
            fprintf(stderr, "oom\n");
            return 1;
        }
        uint64_t offs[16], sizes[16];
        uint32_t pitches[16], heights[16];
        uint64_t expected_off = 0;
        uint64_t tiled_hash = 1469598103934665603ull;
        uint64_t tight_hash = 1469598103934665603ull;
        for (uint32_t m = 0; m < c->mips; ++m) {
            uint64_t ssz = 0, soff = 0;
            if (sceGpaComputeSurfaceSizeOffset(&ssz, &soff, &ti, m, 0)) {
                fprintf(stderr, "offset failed\n");
                return 1;
            }
            if (soff != expected_off) {
                fprintf(stderr, "offset mismatch %s %ux%u mip %u: %llu vs %llu\n",
                        c->fmt, c->w, c->h, m, (unsigned long long)soff,
                        (unsigned long long)expected_off);
                return 1;
            }
            expected_off += ssz;
            offs[m] = soff;
            sizes[m] = ssz;

            GpaTilingParams tp;
            memset(&tp, 0, sizeof(tp));
            if (sceGpaTpInit(&tp, &ti, m, 0)) {
                fprintf(stderr, "tpinit failed\n");
                return 1;
            }
            GpaSurfaceInfo si;
            memset(&si, 0, sizeof(si));
            if (sceGpaComputeSurfaceInfo(&si, &tp)) {
                fprintf(stderr, "surface info failed\n");
                return 1;
            }
            pitches[m] = si.pitch;
            heights[m] = si.height;

            uint32_t mw = c->w >> m;
            if (!mw) mw = 1;
            uint32_t mh = c->h >> m;
            if (!mh) mh = 1;
            uint32_t ew = f->block ? ((mw + 3) / 4) : mw;
            uint32_t eh = f->block ? ((mh + 3) / 4) : mh;
            uint64_t tight_mip = (uint64_t)ew * eh * f->blockbytes;
            uint8_t* tm = (uint8_t*)malloc((size_t)tight_mip);
            uint8_t* back = (uint8_t*)calloc(1, (size_t)sizes[m]);
            if (!tm || !back) {
                fprintf(stderr, "oom\n");
                return 1;
            }
            for (uint64_t k = 0; k < tight_mip; ++k) {
                uint8_t b = pattern_byte((uint32_t)k);
                tm[k] = b;
                tight_hash ^= b;
                tight_hash *= 1099511628211ull;
            }
            GpaTilingParams srctp;
            memset(&srctp, 0, sizeof(srctp));
            srctp.tilemode = GNM_TM_DISPLAY_LINEAR_GENERAL;
            srctp.mingpumode = GNM_GPU_BASE;
            srctp.linearwidth = mw;
            srctp.linearheight = mh;
            srctp.lineardepth = 1;
            srctp.numfragsperpixel = 1;
            srctp.miplevel = 0;
            srctp.bitsperfrag = f->bits;
            srctp.isblockcompressed = f->block;
            GpaError te = sceGpaTileSurface(tiled + offs[m], (size_t)sizes[m], tm,
                                            (size_t)tight_mip, &srctp, &tp);
            if (te) {
                fprintf(stderr, "tile failed %s %ux%u mip %u: %d\n", c->fmt, c->w, c->h, m,
                        (int)te);
                return 1;
            }
            GpaError rte = sceGpaTileSurface(back, (size_t)sizes[m], tiled + offs[m],
                                             (size_t)sizes[m], &tp, &srctp);
            if (rte) {
                fprintf(stderr, "untile failed %s %ux%u mip %u: %d\n", c->fmt, c->w, c->h,
                        m, (int)rte);
                return 1;
            }
            if (memcmp(back, tm, (size_t)tight_mip) != 0) {
                fprintf(stderr, "roundtrip mismatch %s %ux%u mip %u\n", c->fmt, c->w, c->h,
                        m);
                return 1;
            }
            free(tm);
            free(back);
        }
        if (expected_off != total) {
            fprintf(stderr, "total mismatch %s %ux%u: %llu vs %llu\n", c->fmt, c->w, c->h,
                    (unsigned long long)expected_off, (unsigned long long)total);
            return 1;
        }
        for (uint64_t k = 0; k < total; ++k) {
            tiled_hash ^= tiled[k];
            tiled_hash *= 1099511628211ull;
        }

        printf("%s\t%u\t%u\t%u\t%u\t%u\t%u\t%llu\t0x%08x\t", c->fmt, c->srgb, c->w,
               c->h, c->mips, align, sceGnmTexGetPitch(&tex), (unsigned long long)total,
               fmt.asuint);
        for (int w = 0; w < 8; ++w) {
            printf("%08x\t", words[w]);
        }
        for (uint32_t m = 0; m < c->mips; ++m) {
            printf("%s%llu", m ? "," : "", (unsigned long long)offs[m]);
        }
        printf("\t");
        for (uint32_t m = 0; m < c->mips; ++m) {
            printf("%s%llu", m ? "," : "", (unsigned long long)sizes[m]);
        }
        printf("\t");
        for (uint32_t m = 0; m < c->mips; ++m) {
            printf("%s%u", m ? "," : "", pitches[m]);
        }
        printf("\t");
        for (uint32_t m = 0; m < c->mips; ++m) {
            printf("%s%u", m ? "," : "", heights[m]);
        }
        printf("\t%016llx\t%016llx\t1\n", (unsigned long long)tight_hash,
               (unsigned long long)tiled_hash);
        free(tiled);
    }
    return 0;
}
