#version 450
#extension GL_ARB_separate_shader_objects : enable
// p60 GNM 2D sample clear pixel shader.
// Pairs with GNM_EMBEDDED_VSH_FULLSCREEN and a 16-byte constant buffer
// (vec4 clear colour) bound at PS user data slot 0. Same recipe as
// src/render/ps4/shaders/clear.frag.glsl / freegnm-examples misc clear.frag.
layout(location = 0) out vec4 out_color;

layout(binding = 0) uniform Constants {
    vec4 color;
} c;

void main() {
    out_color = c.color;
}
