#version 450
#extension GL_ARB_separate_shader_objects : enable
// GNM 3D mesh vertex shader (task p67), compiled into the static and skinned
// permutations listed in src/render/ps4/scripts/compile_shaders.py.
//
// Preprocessor switches (passed by compile_shaders.py via -DNAME=VALUE):
//   DG_SKINNED  0 = rigid mesh (64-byte vertex stride), 1 = skinned mesh
//               (80-byte stride with JOINTS_0 u8x4 unorm @60 and WEIGHTS_0
//               f32x4 @64; palette UBO at descriptor binding 2).
//   DG_LIT      1 = lit permutation, 0 = unlit (fragment stage).
//   DG_ALPHA_CLIP / DG_TRANSLUCENT / DG_ADDITIVE select fragment blending
//               policy; they do not change vertex outputs.
//
// Vertex attributes (per-attribute GnmBuffer entries in the table bound to
// PTR_VERTEXBUFFERTABLE; common stride 64 static / 80 skinned):
//   location 0: POSITION    f32x3  @ offset 0
//   location 1: NORMAL      f32x3  @ offset 12
//   location 2: TEXCOORD_0  f32x2  @ offset 24
//   location 3: TANGENT     f32x4  @ offset 32 (reserved, not fetched here)
//   location 4: COLOR_0     u8x4   @ offset 48 (unorm, normalized to 0..1)
//   location 5: TEXCOORD_1  f32x2  @ offset 52 (reserved, not fetched here)
//   location 6: JOINTS_0    u8x4   @ offset 60 (unorm; shader scales by 255)
//   location 7: WEIGHTS_0   f32x4  @ offset 64 (skinned only)
// Attributes 3/5 are absent from current permutations, so PSBC's patched
// semantic emitter skips the location gaps and the runtime fetch buffer table
// order is: POSITION, NORMAL, TEXCOORD_0, COLOR_0 [, JOINTS_0, WEIGHTS_0].
//
// Descriptor set 0:
//   binding 0: DgFrameGlobals UBO (272 bytes; V# at table offset 0)
//   binding 2: DgSkinPalette  UBO (8192 bytes = mat4[128]; offset 128)
// The VS PTR_INDIRECTRESOURCETABLE slot is emitted by PSBC when this shader
// uses binding 0/2; the runtime binds the descriptor table at the slot's
// startregister (observed startreg=8 on PS4 base for an attribute VS).

layout(location = 0) in vec3 in_pos;
layout(location = 1) in vec3 in_normal;
layout(location = 2) in vec2 in_uv;
layout(location = 3) in vec4 in_tangent;
layout(location = 4) in vec4 in_color;
layout(location = 5) in vec2 in_uv1;
#if DG_SKINNED
layout(location = 6) in vec4 in_joints;   // GNM_FMT_R8G8B8A8_UNORM
layout(location = 7) in vec4 in_weights;  // GNM_FMT_R32G32B32A32_FLOAT
#endif

layout(location = 0) out vec4 v_world_pos;
layout(location = 1) out vec3 v_normal;
layout(location = 2) out vec2 v_uv;
layout(location = 3) out vec4 v_color;

layout(std140, set = 0, binding = 0) uniform DgFrameGlobals {
    mat4 view_proj;       // offset 0
    mat4 model;           // offset 64
    vec4 camera_pos;      // offset 128: xyz = world camera position, w = 1
    vec4 camera_forward;  // offset 144: xyz = forward vector, w = unused
    vec4 light_dir;       // offset 160: xyz = normalized direction TO light
    vec4 light_color;     // offset 176: rgb = colour * intensity, a = unused
    vec4 ambient;         // offset 192: rgb = ambient light, a = unused
    vec4 misc;            // offset 208: x = time seconds, yzw unused
    vec4 screen_res;      // offset 224: xy = pixels, zw = 1/pixels
    vec4 fog_color;       // offset 240: rgb = fog colour, a = unused
    vec4 fog_params;      // offset 256: x = start, y = end, z = unused, w = blend 0..1
} g;

#if DG_SKINNED
layout(std140, set = 0, binding = 2) uniform DgSkinPalette {
    mat4 bones[128];      // 8192 bytes; column-major skinning matrices
} sk;
#endif

out gl_PerVertex {
    vec4 gl_Position;
};

void main() {
    vec3 local_pos = in_pos;
    vec3 local_nrm = in_normal;
#if DG_SKINNED
    int j0 = clamp(int(in_joints.x * 255.0 + 0.5), 0, 127);
    int j1 = clamp(int(in_joints.y * 255.0 + 0.5), 0, 127);
    int j2 = clamp(int(in_joints.z * 255.0 + 0.5), 0, 127);
    int j3 = clamp(int(in_joints.w * 255.0 + 0.5), 0, 127);
    mat4 skin = sk.bones[j0] * in_weights.x + sk.bones[j1] * in_weights.y +
                sk.bones[j2] * in_weights.z + sk.bones[j3] * in_weights.w;
    local_pos = (skin * vec4(in_pos, 1.0)).xyz;
    local_nrm = mat3(skin) * in_normal;
#endif
    vec4 world = g.model * vec4(local_pos, 1.0);
    v_world_pos = world;
    v_normal = mat3(g.model) * local_nrm;
    v_uv = in_uv;
    v_color = in_color;
    gl_Position = g.view_proj * world;
}
