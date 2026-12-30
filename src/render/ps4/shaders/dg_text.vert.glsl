#version 450
#extension GL_ARB_separate_shader_objects : enable
// GNM bitmap/SDF text vertex shader (task p67).
// Same 32-byte Gnm2DVertex layout as dg_ui/dg_2d:
//   location 0: vec2 position (f32x2 @0), location 1: vec2 uv (f32x2 @8),
//   location 2: vec4 vertex colour (f32x4 @16).
// Text colour, BMFont/SDF uv rect and alpha clip params are in the fragment
// stage. Kept as its own source so text-specific vertex tweaks stay local.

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
