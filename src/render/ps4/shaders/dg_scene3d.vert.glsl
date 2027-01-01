#version 450
#extension GL_ARB_separate_shader_objects : enable
// GNM 3D scene vertex shader (task p23).
//
// Vertex fetch uses six interleaved streams over the 64-byte Gnm3DVertex ABI
// (src/render/scene3d/scene3d.h):
//   location 0  vec3  POSITION     GNM_FMT_R32G32B32_FLOAT   offset  0
//   location 1  vec3  NORMAL       GNM_FMT_R32G32B32_FLOAT   offset 12
//   location 2  vec2  TEXCOORD_0   GNM_FMT_R32G32_FLOAT      offset 24
//   location 3  vec4  TANGENT      GNM_FMT_R32G32B32A32_FLOAT offset 32
//   location 4  vec4  COLOR_0      GNM_FMT_R8G8B8A8_UNORM    offset 48
//   location 5  vec2  TEXCOORD_1   GNM_FMT_R32G32_FLOAT      offset 52
//
// VS constant buffer: set 0, binding 0, bound at VS user data slot 6 as a
// 16-byte { GnmBuffer } descriptor (same recipe as PS4-OpenGNM/freegnm-examples
// gltf.vert.glsl; matrices are uploaded column-major so `mvp * pos` matches the
// CPU row-major mat4_mul_vec4 math). The pixel shader reads the same buffer at
// binding 12 (offset 0x30 in the 0x40-byte PS texture+sampler+constbuf set).
//
// All six vertex inputs feed exported interpolants so PSBC keeps them in the
// VS input usage slot table and the 6 vertex buffer descriptors always map to
// offsets 0/12/24/32/48/52. Lighting is not applied: the recovered materials
// are unlit parameter sets (docs/ps4/shaders.md, x08 material summary), so
// the fragment stage is the CPU reference's texel * vertex colour * tint.

layout(set = 0, binding = 0) uniform Scene3DConstants {
    mat4 mvp;     // view_projection * model (column-major)
    mat4 model;   // actor world transform (column-major)
    vec4 tint;    // material tint * alpha (rgb, a)
    vec4 params;  // x = alpha cutoff, y = masked discard flag, z/w reserved
} c;

layout(location = 0) in vec3 inpos;
layout(location = 1) in vec3 innormal;
layout(location = 2) in vec2 inuv0;
layout(location = 3) in vec4 intangible;
layout(location = 4) in vec4 incolor;
layout(location = 5) in vec2 inuv1;

layout(location = 0) out vec3 outnormal;
layout(location = 1) out vec2 outuv;
layout(location = 2) out vec4 outcolor;
layout(location = 3) out vec3 outtangent;
layout(location = 4) out vec2 outuv1;

out gl_PerVertex {
    vec4 gl_Position;
};

void main() {
    vec4 worldpos = c.model * vec4(inpos, 1.0);
    gl_Position = c.mvp * vec4(inpos, 1.0);
    outnormal = mat3(c.model) * innormal;
    outuv = inuv0;
    outcolor = incolor * c.tint;
    outtangent = intangible.xyz;
    outuv1 = inuv1;
}
