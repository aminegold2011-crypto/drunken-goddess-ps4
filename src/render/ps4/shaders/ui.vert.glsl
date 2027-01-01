#version 450
// Pixel-space UI quad vertex stage (top-left origin, y down).
// in_position is a unit quad corner in 0..1; the push constant places it.
layout(location = 0) in vec2 in_position;
layout(location = 1) in vec2 in_uv;
layout(location = 2) in vec4 in_color;

layout(push_constant) uniform UiPush {
    vec2 viewport_size;  // framebuffer size in pixels
    vec2 origin;         // rect top-left in pixels
    vec2 size;           // rect size in pixels
    vec4 color;          // vertex tint multiplied with texture
} ui;

layout(location = 0) out vec2 out_uv;
layout(location = 1) out vec4 out_color;

void main() {
    vec2 pixel = ui.origin + in_position * ui.size;
    vec2 ndc = vec2(pixel.x / ui.viewport_size.x * 2.0 - 1.0,
                    1.0 - pixel.y / ui.viewport_size.y * 2.0);
    out_uv = in_uv;
    out_color = in_color * ui.color;
    gl_Position = vec4(ndc, 0.0, 1.0);
}
