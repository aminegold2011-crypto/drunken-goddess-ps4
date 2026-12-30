#version 450
#extension GL_ARB_separate_shader_objects : enable
// GNM bitmap + signed-distance-field text fragment shader (task p67).
//
// Descriptor set 0 layout (identical to dg_ui.frag):
//   binding 0: uniform buffer DgUiParams (64 bytes)
//   binding 1: combined image sampler tex
//   set size: 112 bytes
// Modes (u.clip.z):
//   0.0 = bitmap glyph atlas: colour = tex.rgba * vertex colour * tint, optional
//         alpha clip at u.clip.x (typical 0.3333 for UI / 0.5 for cut-in mats).
//   >0.5 = SDF glyph atlas: distance stored in the R channel of tex; alpha is
//         smoothstep(edge - width, edge + width, tex.r), where edge = u.clip.x
//         and width = u.clip.y (e.g. edge 0.5, width 0.05 for a 1-texel antialias).
//         RGB comes from vertex colour * tint so the atlas only carries a mask.

layout(location = 0) in vec2 in_uv;
layout(location = 1) in vec4 in_color;

layout(location = 0) out vec4 out_color;

layout(std140, set = 0, binding = 0) uniform DgUiParams {
    vec4 tint;     // offset 0:  rgb multiplier, a = global alpha
    vec4 uv_rect;  // offset 16: xy = uv offset, zw = uv scale
    vec4 clip;     // offset 32: x = clip/edge, y = SDF width, z = SDF mode, w reserved
    vec4 extra;    // offset 48: reserved (0)
} u;

layout(set = 0, binding = 1) uniform sampler2D tex;

void main() {
    vec2 uv = in_uv * u.uv_rect.zw + u.uv_rect.xy;
    vec4 t = texture(tex, uv);
    vec4 c;
    if (u.clip.z > 0.5) {
        float edge = u.clip.x;
        float width = max(u.clip.y, 0.0001);
        float a = smoothstep(edge - width, edge + width, t.r);
        c = vec4(u.tint.rgb * in_color.rgb, a * u.tint.a * in_color.a);
        if (c.a <= 0.0) {
            discard;
        }
    } else {
        c = t * in_color * u.tint;
        if (u.clip.x > 0.0 && c.a < u.clip.x) {
            discard;
        }
    }
    out_color = c;
}
