#version 450
#extension GL_ARB_separate_shader_objects : enable
// GNM 2D backend vertex shader (s06).
//
// Inputs come from three interleaved vertex buffers (stride 32 bytes) with a
// fetch shader generated from the PSBC input semantic tables:
//   location 0: vec2 NDC position  (GNM_FMT_R32G32_FLOAT,         offset 0)
//   location 1: vec2 UV            (GNM_FMT_R32G32_FLOAT,         offset 8)
//   location 2: vec4 vertex colour (GNM_FMT_R32G32B32A32_FLOAT,   offset 16)
// The backend already transforms pixel coordinates to canonical NDC
// (x -1..1 left->right, y -1..1 top->bottom), so there is no constant buffer
// and no matrix multiply here. Mirrors PS4-OpenGNM/freegnm-examples
// gltf/assets/misc/font.vert.glsl minus the projection matrix.

layout(location = 0) in vec2 inpos;
layout(location = 1) in vec2 inuv;
layout(location = 2) in vec4 incolor;

layout(location = 0) out vec2 outuv;
layout(location = 1) out vec4 outcolor;

out gl_PerVertex {
    vec4 gl_Position;
};

void main() {
    gl_Position = vec4(inpos, 0.0, 1.0);
    outuv = inuv;
    outcolor = incolor;
}
