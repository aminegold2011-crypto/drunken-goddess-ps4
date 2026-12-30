#version 450
#extension GL_ARB_separate_shader_objects : enable
// GNM textured UI quad fragment shader (task p67).
//
// Descriptor set 0 layout (PSBC, binding N at offset N*64):
//   binding 0: uniform buffer DgUiParams (64 bytes, V# 16B @ offset 0)
//   binding 1: combined image sampler tex (T# 32B + S# 16B @ offset 64)
//   set size: 112 bytes
// PS input usage slot PTR_INDIRECTRESOURCETABLE is bound at PS user data
// slot 2 (startreg=2) on PS4 base. Vertex inputs are dg_ui.vert's
// out_uv (location 0) and out_color (location 1).

layout(location = 0) in vec2 in_uv;
layout(location = 1) in vec4 in_color;

layout(location = 0) out vec4 out_color;

layout(std140, set = 0, binding = 0) uniform DgUiParams {
    vec4 tint;     // offset 0:  rgb multiplier, a = global alpha
    vec4 uv_rect;  // offset 16: xy = uv offset, zw = uv scale
    vec4 clip;     // offset 32: x = alpha clip threshold (0 disables), yzw reserved
    vec4 extra;    // offset 48: reserved (0)
} u;

layout(set = 0, binding = 1) uniform sampler2D tex;

void main() {
    vec2 uv = in_uv * u.uv_rect.zw + u.uv_rect.xy;
    vec4 c = texture(tex, uv) * in_color * u.tint;
    if (u.clip.x > 0.0 && c.a < u.clip.x) {
        discard;
    }
    out_color = c;
}
