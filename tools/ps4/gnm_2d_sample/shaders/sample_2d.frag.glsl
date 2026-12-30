#version 450
#extension GL_ARB_separate_shader_objects : enable
// p60 GNM 2D sample texture pixel shader.
//
// Descriptor set 0 binding 0 is the { GnmTexture, GnmSampler } pair (0x30
// bytes) bound at PS user data slot 0. Used for the real BC7 (sRGB) UI button
// and BC3 (sRGB) help-icon textures: output is vertex tint * sampled texel.
// Mirrors src/render/ps4/shaders/dg_2d.frag.glsl and freegnm-examples
// gltf/assets/misc/font.frag.glsl.

layout(location = 0) in vec2 inuv;
layout(location = 1) in vec4 incolor;

layout(location = 0) out vec4 out_color;

layout(set = 0, binding = 0) uniform sampler2D tex;

void main() {
    out_color = incolor * texture(tex, inuv);
}
