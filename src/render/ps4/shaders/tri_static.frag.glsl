#version 450
#extension GL_ARB_separate_shader_objects : enable
// GNM M1 static triangle fragment stage: pass interpolated vertex colour.
layout(location = 0) in vec4 in_color;
layout(location = 0) out vec4 out_color;

void main() {
    out_color = in_color;
}
