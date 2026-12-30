#version 450
#extension GL_ARB_separate_shader_objects : enable
// GNM clear pixel shader: pairs with GNM_EMBEDDED_VSH_FULLSCREEN and a
// 16-byte constant buffer (vec4 clear colour) reached through the PS
// descriptor table (binding 0, V# at offset 0). PSBC emits a
// PTR_INDIRECTRESOURCETABLE input usage slot at startregister 2 on PS4 base;
// bind that user-data slot to the 16-byte descriptor table.
// Matches PS4-OpenGNM/freegnm-examples triangle/assets/misc/clear.frag.glsl.
layout(location = 0) out vec4 out_color;

layout(binding = 0) uniform Constants {
    vec4 color;
} c;

void main() {
    out_color = c.color;
}
