#version 450
#extension GL_ARB_separate_shader_objects : enable
// GNM UI textured-quad / text vertex shader (task p67).
//
// Vertex format: the 32-byte Gnm2DVertex shared with dg_2d (p60):
//   location 0: vec2 position in canonical NDC  (f32x2, offset 0)
//   location 1: vec2 texture coordinate         (f32x2, offset 8)
//   location 2: vec4 vertex colour              (f32x4, offset 16)
// The backend already converts pixel coordinates to canonical NDC, so the
// vertex stage only forwards uv/colour. UV rect, tint, alpha clip and the
// texture live in the fragment stage (descriptor set 0: binding 0 params UBO,
// binding 1 combined image sampler).

layout(location = 0) in vec2 in_pos;
layout(location = 1) in vec2 in_uv;
layout(location = 2) in vec4 in_color;

layout(location = 0) out vec2 out_uv;
layout(location = 1) out vec4 out_color;

out gl_PerVertex {
    vec4 gl_Position;
};

void main() {
    gl_Position = vec4(in_pos, 0.0, 1.0);
    out_uv = in_uv;
    out_color = in_color;
}
