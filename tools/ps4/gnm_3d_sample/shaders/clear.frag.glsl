#version 450
#extension GL_ARB_separate_shader_objects : enable
// p61 GNM 3D sample clear pixel shader (same recipe as the p60 2D sample and
// freegnm-examples misc clear.frag).
// Pairs with GNM_EMBEDDED_VSH_FULLSCREEN and a 16-byte constant buffer
// (vec4 clear colour) bound at PS user data slot 2 (the compiled
// PTR_RESOURCETABLE startreg; do not copy p60's slot-0 binding).
layout(location = 0) out vec4 out_color;

layout(binding = 0) uniform Constants {
    vec4 color;
} c;

void main() {
    out_color = c.color;
}
