#version 450
#extension GL_ARB_separate_shader_objects : enable
// GNM 3D scene fragment shader (task p23).
//
// PS descriptor set at PS user data slot 0 is 0x40 bytes:
//   offset 0x00  GnmTexture  sampler2D at binding 0
//   offset 0x20  GnmSampler  (bilinear, repeat for mesh textures)
//   offset 0x30  GnmBuffer   Scene3DConstants at binding 12 (0.30 = 12 * 4,
//                            PSBC's required explicit binding order, see
//                            PS4-OpenGNM/freegnm-examples gltf.frag.glsl).
//
// Colour pipeline matches the CPU reference rasterizer:
//   out = texture(tex, uv) * vertex_color * tint   (all straight alpha)
// Masked materials discard fragments with out.a < alpha_cutoff. Translucent /
// additive blending and depth writes are fixed-function GNM state
// (gnm_scene3d.h), not shader branches.

layout(set = 0, binding = 0) uniform sampler2D tex;

layout(set = 0, binding = 12) uniform Scene3DConstants {
    mat4 mvp;
    mat4 model;
    vec4 tint;
    vec4 params;  // x = alpha cutoff, y = masked discard flag, z/w reserved
} c;

layout(location = 0) in vec3 innormal;
layout(location = 1) in vec2 inuv;
layout(location = 2) in vec4 incolor;
layout(location = 3) in vec3 intangent;
layout(location = 4) in vec2 inuv1;

layout(location = 0) out vec4 out_color;

void main() {
    vec4 sampled = texture(tex, inuv);
    vec4 color = sampled * incolor;
    if (c.params.y > 0.5 && color.a < c.params.x) {
        discard;
    }
    out_color = color;
}
