#version 450
#extension GL_ARB_separate_shader_objects : enable
// GNM 3D mesh fragment shader (task p67). Shared by the static/skinned and
// lit/unlit/masked/translucent/additive permutations; permutation switches
// come from compile_shaders.py (DG_LIT, DG_ALPHA_CLIP, DG_TRANSLUCENT,
// DG_ADDITIVE; DG_SKINNED only affects the vertex stage).
//
// Descriptor set 0 layout (PSBC, binding N at table offset N*64):
//   binding 0: DgFrameGlobals UBO  (272 bytes, V# @ offset 0)
//   binding 1: DgMaterial UBO      (80 bytes, V# @ offset 64)
//   binding 3: albedo combined sampler (48 bytes @ offset 192)
//   set size: 240 bytes
// Binding 2 (DgSkinPalette) is vertex-stage only; the shared 240-byte table
// still has room for it at offset 128 so VS and PS can point at the same
// descriptor table buffer.
//
// Baseline shading model (honest scope: not recovered UE5 material graphs):
//   base = albedo * vertex_color * tint, optional alpha clip at clip.x
//   lit  = base.rgb * (ambient + light_color * max(dot(n, light_dir), 0))
//   unlit= base.rgb
//   both add emissive.rgb and emissive.rgb * fresnel * params.z (rim)
//   fog  = mix(lit, fog_color.rgb, depth fade * fog_params.w)
// params.x/y (roughness/metallic) are reserved in the ABI for the later PBR
// permutation and are unused by this baseline.
//
// Output alpha convention: opaque permutations emit straight-alpha rgb; the
// translucent and additive permutations emit premultiplied rgb (rgb * a) to
// pair with ONE/ONE_MINUS_SRC_ALPHA and ONE/ONE blending respectively (see
// the output block at the end of main and docs/ps4/gnm_shader_bank.md).

layout(location = 0) in vec4 v_world_pos;
layout(location = 1) in vec3 v_normal;
layout(location = 2) in vec2 v_uv;
layout(location = 3) in vec4 v_color;

layout(location = 0) out vec4 out_color;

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

layout(std140, set = 0, binding = 1) uniform DgMaterial {
    vec4 tint;      // offset 0:  rgb multiplier, a = global alpha
    vec4 uv_rect;   // offset 16: xy = uv offset, zw = uv scale
    vec4 clip;      // offset 32: x = alpha clip threshold (0 disables in non-masked), yzw reserved
    vec4 emissive;  // offset 48: rgb = emissive/rim colour, a reserved
    vec4 params;    // offset 64: x = roughness*, y = metallic*, z = rim strength, w reserved
} m;

layout(set = 0, binding = 3) uniform sampler2D albedo_tex;

void main() {
    vec2 uv = v_uv * m.uv_rect.zw + m.uv_rect.xy;
    vec4 base = texture(albedo_tex, uv) * v_color * m.tint;
#if DG_ALPHA_CLIP
    if (base.a < m.clip.x) {
        discard;
    }
#else
    if (m.clip.x > 0.0 && base.a < m.clip.x) {
        discard;
    }
#endif

    vec3 n = normalize(v_normal);
    vec3 view_dir = normalize(g.camera_pos.xyz - v_world_pos.xyz);
#if DG_LIT
    vec3 l = normalize(g.light_dir.xyz);
    float ndl = max(dot(n, l), 0.0);
    vec3 shade = g.ambient.rgb + g.light_color.rgb * ndl;
    vec3 color = base.rgb * shade;
#else
    vec3 color = base.rgb;
#endif
    color += m.emissive.rgb;

    float fresnel = pow(1.0 - max(dot(n, view_dir), 0.0), 3.0);
    color += m.emissive.rgb * fresnel * m.params.z;

    float dist = length(g.camera_pos.xyz - v_world_pos.xyz);
    float fog_t = clamp((dist - g.fog_params.x) / max(g.fog_params.y - g.fog_params.x, 0.0001), 0.0, 1.0);
    fog_t *= g.fog_params.w;
    color = mix(color, g.fog_color.rgb, fog_t);

// Output convention (selected at compile time):
//   opaque      (lit, unlit, masked): straight alpha rgb, alpha = base.a;
//               pipeline blend NONE/ONE with depth write + test.
//   translucent (translucent_lit, translucent_unlit): premultiplied
//               rgb * base.a, alpha = base.a; pipeline blend ONE /
//               ONE_MINUS_SRC_ALPHA, depth write off.
//   additive    (additive): premultiplied rgb * base.a, alpha = 0.0;
//               pipeline blend ONE / ONE (alpha ONE/ONE or ZERO/ONE leaves
//               the target alpha untouched), depth write off.
// DG_TRANSLUCENT / DG_ADDITIVE are real code switches (no duplicate .sb).
#if DG_ADDITIVE
    out_color = vec4(max(color, vec3(0.0)) * base.a, 0.0);
#elif DG_TRANSLUCENT
    out_color = vec4(max(color, vec3(0.0)) * base.a, base.a);
#else
    out_color = vec4(max(color, vec3(0.0)), base.a);
#endif
}
