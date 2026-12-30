#version 450
// Canonical textured triangle vertex stage (RADV/Vulkan target; matches the
// clip-space vertices and UVs in host_main.cpp when view_proj is identity).
layout(location = 0) in vec3 in_position;
layout(location = 1) in vec2 in_uv;

layout(set = 0, binding = 0) uniform SceneParams {
    mat4 view_proj;
} scene;

layout(location = 0) out vec2 out_uv;

void main() {
    out_uv = in_uv;
    gl_Position = scene.view_proj * vec4(in_position, 1.0);
}
