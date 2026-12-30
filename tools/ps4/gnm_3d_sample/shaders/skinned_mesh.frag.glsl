#version 450
#extension GL_ARB_separate_shader_objects : enable
// PS4 GNM skinned 3D mesh fragment shader (task p61).
//
// PS descriptor set at PS user data slot 2 (the startreg of the compiled
// PTR_RESOURCETABLE usage slot; `s_load_dwordx8 s[8:15], s[2:3], 0x00`):
// binding 0 combined image sampler = 48 bytes { GnmTexture (0x20),
// GnmSampler (0x10) }, the same layout as the project's 2D GNM path.
// Lambert shading is computed in the vertex shader and arrives as in_shade;
// this shader only samples the base-colour texture and modulates it:
//   out = vec4(texture(albedo, uv).rgb * in_shade, 1.0)
// host_reference.cpp rasterises the same per-vertex uv/shade with the same
// bilinear REPEAT-wrap sampler (the source GLB UVs exceed 1.0, so the GNM
// sampler uses GNM_TEX_CLAMP_WRAP).

layout(set = 0, binding = 0) uniform sampler2D albedo;

layout(location = 0) in vec2 in_uv;
layout(location = 1) in float in_shade;

layout(location = 0) out vec4 out_color;

void main() {
    vec3 tex = texture(albedo, in_uv).rgb;
    out_color = vec4(tex * in_shade, 1.0);
}
