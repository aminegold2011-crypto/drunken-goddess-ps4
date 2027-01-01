#version 450
#extension GL_ARB_separate_shader_objects : enable
// GNM 2D backend fragment shader (s06).
//
// Descriptor set 0, binding 0 is the { GnmTexture, GnmSampler } descriptor set
// bound at PS user data slot 0 (0x30 bytes). Output is the interpolated vertex
// colour modulated by the sampled texel. Mirrors
// PS4-OpenGNM/freegnm-examples gltf/assets/misc/font.frag.glsl.

layout(location = 0) in vec2 inuv;
layout(location = 1) in vec4 incolor;

layout(location = 0) out vec4 out_color;

layout(set = 0, binding = 0) uniform sampler2D tex;

void main() {
    out_color = incolor * texture(tex, inuv);
}
