#version 450
#extension GL_ARB_separate_shader_objects : enable
// GNM M1 static vertex-pull triangle (no fetch shader / vertex buffer):
// gl_VertexIndex selects one of three vertices, same pattern as the
// PS4-OpenGNM/opengnm-psbc hardware-validated triangle sample.
layout(location = 0) out vec4 out_color;

out gl_PerVertex {
    vec4 gl_Position;
};

void main() {
    vec2 pos;
    float t;
    if (gl_VertexIndex == 0) {
        pos = vec2(0.0, -0.6);
        t = 0.1;
    } else if (gl_VertexIndex == 1) {
        pos = vec2(-0.6, 0.55);
        t = 0.5;
    } else {
        pos = vec2(0.6, 0.55);
        t = 0.9;
    }
    gl_Position = vec4(pos, 0.5, 1.0);
    out_color = vec4(1.0, t, 0.2, 1.0);
}
