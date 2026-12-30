#version 450
// Canonical textured triangle fragment stage: nearest, clamp-to-edge sample.
layout(set = 0, binding = 1) uniform sampler2D scene_tex;

layout(location = 0) in vec2 in_uv;
layout(location = 0) out vec4 out_color;

void main() {
    out_color = texture(scene_tex, in_uv);
}
