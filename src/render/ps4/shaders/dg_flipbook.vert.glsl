#version 450
#extension GL_ARB_separate_shader_objects : enable
// GNM flipbook / sprite-sheet vertex shader (task p67).
//
// Vertex format: 32-byte Gnm2DVertex (position f32x2 @0, uv f32x2 @8,
// vertex colour f32x4 @16). The per-draw DgUiParams UBO (descriptor set 0,
// binding 0) supplies the sprite-sheet sub-rect: uv = uv * zw + xy.
// Because this vertex stage uses a descriptor table, the runtime binds the
// VS PTR_INDIRECTRESOURCETABLE pointer at the slot's startregister (observed
// startreg=8 on PS4 base for an attribute VS with descriptors) in addition
// to SUBPTR_FETCHSHADER (startreg=2) and PTR_VERTEXBUFFERTABLE (startreg=4).

layout(location = 0) in vec2 in_pos;
layout(location = 1) in vec2 in_uv;
layout(location = 2) in vec4 in_color;

layout(location = 0) out vec2 out_uv;
layout(location = 1) out vec4 out_color;

layout(std140, set = 0, binding = 0) uniform DgUiParams {
    vec4 tint;     // offset 0:  rgb multiplier, a = global alpha
    vec4 uv_rect;  // offset 16: xy = frame uv offset, zw = frame uv scale
    vec4 clip;     // offset 32: x = alpha clip threshold (0 disables), yzw reserved
    vec4 extra;    // offset 48: reserved (0)
} u;

out gl_PerVertex {
    vec4 gl_Position;
};

void main() {
    gl_Position = vec4(in_pos, 0.0, 1.0);
    out_uv = in_uv * u.uv_rect.zw + u.uv_rect.xy;
    out_color = in_color;
}
