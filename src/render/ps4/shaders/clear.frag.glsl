#version 450
#extension GL_ARB_separate_shader_objects : enable
// GNM clear pixel shader: pairs with GNM_EMBEDDED_VSH_FULLSCREEN and a
// 16-byte constant buffer (vec4 clear colour) at PS user data slot 0.
// Matches PS4-OpenGNM/freegnm-examples triangle/assets/misc/clear.frag.glsl.
layout(location = 0) out vec4 out_color;

layout(binding = 0) uniform Constants {
    vec4 color;
} c;

void main() {
    out_color = c.color;
}
