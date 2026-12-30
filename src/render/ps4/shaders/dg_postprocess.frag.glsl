#version 450
#extension GL_ARB_separate_shader_objects : enable
// GNM post-process fragment shader (task p67).
//
// Descriptor set 0 layout (PSBC binding N at table offset N*64):
//   binding 0: uniform buffer DgPostParams (64 bytes, V# @ offset 0)
//   binding 1: scene_color combined sampler   (@ offset 64, 48 bytes)
//   binding 2: scene_depth combined sampler   (@ offset 128, 48 bytes)
//   binding 3: custom_depth combined sampler  (@ offset 192, 48 bytes)
//   binding 4: post_textures[24]              (@ offset 256, 24*48 = 1152 bytes)
//   set size: 1408 bytes
// The 24-entry array covers gradient/LevelLook/LUT style lookups; slot 0 is
// sampled as a 256x1 RGB LUT along the horizontal axis (a 1x1 white fallback
// texture is an identity LUT). All 24 entries must still be backed by valid
// combined image samplers in the table because PSBC allocates the full array.
//
// Parameters (std140):
//   grade.x = exposure multiplier (1 = unchanged)
//   grade.y = saturation (1 = unchanged)
//   grade.z = contrast around 0.5 (1 = unchanged)
//   grade.w = vignette strength (0 = disabled, typical 0..0.5)
//   fx.x    = scene depth scale: color *= mix(1, scene_depth, fx.x)
//   fx.y    = custom depth mix: color = mix(color, vec3(custom_depth), fx.y)
//   fx.z    = LUT mix: color = mix(color, color * lut, fx.z)
//   fx.w    = reserved / time (not used by the base pass)
//   tint    = rgb output multiplier
//   resolution.xy = render target size in pixels, zw = 1/size
// Output alpha is 1.0 (HDR colour is written to the bound render target).

layout(location = 0) out vec4 out_color;

layout(std140, set = 0, binding = 0) uniform DgPostParams {
    vec4 grade;
    vec4 fx;
    vec4 tint;
    vec4 resolution;
} p;

layout(set = 0, binding = 1) uniform sampler2D scene_color;
layout(set = 0, binding = 2) uniform sampler2D scene_depth;
layout(set = 0, binding = 3) uniform sampler2D custom_depth;
layout(set = 0, binding = 4) uniform sampler2D post_textures[24];

void main() {
    vec2 uv = gl_FragCoord.xy * p.resolution.zw;
    vec3 color = texture(scene_color, uv).rgb;
    float scene_d = texture(scene_depth, uv).r;
    float custom_d = texture(custom_depth, uv).r;

    color *= p.grade.x;
    color = (color - 0.5) * p.grade.z + 0.5;
    float luma = dot(color, vec3(0.2126, 0.7152, 0.0722));
    color = mix(vec3(luma), color, p.grade.y);

    vec3 lut = texture(post_textures[0], vec2(clamp(luma, 0.0, 1.0), 0.5)).rgb;
    color = mix(color, color * lut, p.fx.z);

    color *= mix(1.0, scene_d, p.fx.x);
    color = mix(color, vec3(custom_d), p.fx.y);
    color *= p.tint.rgb;

    vec2 c = uv - 0.5;
    float vig = clamp(1.0 - p.grade.w * dot(c, c) * 2.0, 0.0, 1.0);
    color *= vig;

    out_color = vec4(max(color, vec3(0.0)), 1.0);
}
