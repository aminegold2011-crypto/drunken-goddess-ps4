#version 450
// UI quad fragment stage. The pipeline blends with
// srcAlpha / oneMinusSrcAlpha (color) and one / oneMinusSrcAlpha (alpha).
layout(set = 0, binding = 0) uniform sampler2D ui_tex;

layout(location = 0) in vec2 in_uv;
layout(location = 1) in vec4 in_color;
layout(location = 0) out vec4 out_color;

void main() {
    out_color = texture(ui_tex, in_uv) * in_color;
}
