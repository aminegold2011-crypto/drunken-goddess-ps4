#version 450
#extension GL_ARB_separate_shader_objects : enable
// p60 GNM 2D sample font-atlas pixel shader.
//
// Descriptor set 0 binding 0 is a GNM_FMT_R8_UNORM 1024x1024 font atlas page
// bound at PS user data slot 0 (same { GnmTexture, GnmSampler } descriptor
// set layout as sample_2d.frag). The R8 page holds FreeType coverage bytes;
// the shader turns coverage into straight-alpha text and the pipeline blends
// with color: SRC_ALPHA / ONE_MINUS_SRC_ALPHA, alpha: ONE /
// ONE_MINUS_SRC_ALPHA.

layout(location = 0) in vec2 inuv;
layout(location = 1) in vec4 incolor;

layout(location = 0) out vec4 out_color;

layout(set = 0, binding = 0) uniform sampler2D atlas;

void main() {
    float coverage = texture(atlas, inuv).r;
    out_color = vec4(incolor.rgb, incolor.a * coverage);
}
