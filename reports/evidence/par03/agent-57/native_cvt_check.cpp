#include <cstdio>
#include <cstdint>
#include <cmath>
#include <xmmintrin.h>

static int32_t rank_req_value_x86(int32_t thr, float scale, int32_t base, int32_t adj) {
    float two = scale + scale;
    float prod = (float)thr * two;
    float x = -0.5f - prod;
    int32_t raw = _mm_cvtss_si32(_mm_set_ss(x)); // cvtss2si eax, xmm (round-nearest-even)
    int32_t eax = raw >> 1;                       // sar eax, 1
    int32_t ecx = base - eax;
    if (adj != 0) {
        int32_t r = ecx + adj;
        return r < 0 ? 0 : r;
    }
    return ecx;
}

int main() {
    struct V { int32_t thr; float scale; int32_t base; int32_t adj; };
    V vs[] = {
        {2147483647, 0.68f, -5, -10},
        {2147483647, 0.68f, -5, 0},
        {2147483647, 0.68f, -5, 5},
        {-2147483648, 0.68f, -5, 0},
        {-2147483648, 0.68f, 46, 0},
        {0, 0.68f, 0, 0},
        {1, 0.68f, 1, 0},
        {37, 0.68f, 1, 0},
        {2147483647, 1.0f, 0, 10},
        {1073741824, 0.68f, 0, 0},
        {1579032000, 0.68f, 0, 0},
        {1579032001, 0.68f, 0, 0},
    };
    for (auto &v : vs) {
        float two = v.scale + v.scale;
        float prod = (float)v.thr * two;
        float x = -0.5f - prod;
        int r = rank_req_value_x86(v.thr, v.scale, v.base, v.adj);
        printf("thr=%d scale=%.9g base=%d adj=%d x=%.9g result=%d\n", v.thr, v.scale, v.base, v.adj, x, r);
    }
    return 0;
}
