#version 450
#extension GL_ARB_separate_shader_objects : enable
// GNM flipbook / sprite-sheet fragment shader (task p67).
//
// Descriptor set 0 layout (same as dg_ui/dg_text):
//   binding 0: uniform buffer DgUiParams (64 bytes) - tint + alpha clip
//   binding 1: combined image sampler tex
//   set size: 112 bytes
// The vertex stage already applied uv_rect to the sprite coordinate; the
// fragment stage tints, optionally alpha-clips (u.clip.x > 0) and outputs
// straight (non-premultiplied) alpha for standard SRC_ALPHA blending.

layout(location = 0) in vec2 in_uv;
layout(location = 1) in vec4 in_color;

layout(location = 0) out vec4 out_color;

layout(std140, set = 0, binding = 0) uniform DgUiParams {
    vec4 tint;     // offset 0:  rgb multiplier, a = global alpha
    vec4 uv_rect;  // offset 16: xy = uv offset, zw = uv scale (applied in VS)
    vec4 clip;     // offset 32: x = alpha clip threshold (0 disables), yzw reserved
    vec4 extra;    // offset 48: reserved (0)
} u;

layout(set = 0, binding = 1) uniform sampler2D tex;

void main() {
    vec4 c = texture(tex, in_uv) * in_color * u.tint;
    if (u.clip.x > 0.0 && c.a < u.clip.x) {
        discard;
    }
    out_color = c;
}
