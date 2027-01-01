/*
 * Small C ABI wrapper around vgmstream's clean-room BINKA decoder (UEBA mode).
 * Part of task e03 (audio extraction pipeline); no proprietary code.
 */
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
#include <math.h>
#include "binka_dec.h"

#ifdef _WIN32
#define EXPORT __declspec(dllexport)
#else
#define EXPORT __attribute__((visibility("default")))
#endif

EXPORT void* binka_open(int sample_rate, int channels, int mode) {
    return (void*)binka_init(sample_rate, channels, mode == 1 ? BINKA_UEBA : BINKA_BFC);
}

EXPORT int binka_frames(void* h) {
    return binka_get_frame_samples((binka_handle_t*)h);
}

EXPORT int binka_decode_packet(void* h, const unsigned char* src, int src_size, float* dst) {
    return binka_decode((binka_handle_t*)h, (unsigned char*)src, src_size, dst);
}

/*
 * Decode one packet and convert the interleaved PCM16-like floats (vgmstream
 * SFMT_F16 convention, +-32767.0 full scale) to signed 16-bit PCM the same
 * way vgmstream does when copying f16 -> s16: clamp(lrintf(x), -32768, 32767).
 * dst must hold at least binka_frames(h) * channels int16 samples.
 */
EXPORT int binka_decode_pcm16(void* h, const unsigned char* src, int src_size,
                              int channels, int16_t* dst) {
    float tmp[2048 * 8];
    if (!h || channels < 1 || channels > 8) return -1;
    int n = binka_decode((binka_handle_t*)h, (unsigned char*)src, src_size, tmp);
    if (n <= 0) return n;
    int total = n * channels;
    for (int i = 0; i < total; i++) {
        long r = lrintf(tmp[i]);
        if (r > 32767) r = 32767;
        else if (r < -32768) r = -32768;
        dst[i] = (int16_t)r;
    }
    return n;
}

EXPORT void binka_reset_state(void* h) {
    binka_reset((binka_handle_t*)h);
}

EXPORT void binka_close(void* h) {
    binka_free((binka_handle_t*)h);
}
