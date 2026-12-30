#version 450
#extension GL_ARB_separate_shader_objects : enable
// GNM fullscreen post-process vertex shader (task p67).
// Attribute-less fullscreen triangle from gl_VertexIndex (no fetch shader and
// no descriptor slots; same pattern as tri_static.vert which PSBC lowers with
// numinputusageslots=0). Draw with 3 vertices, no vertex buffer table.
// The fragment stage derives uv from gl_FragCoord and the resolution
// parameter, so this VS is also compatible with GNM_EMBEDDED_VSH_FULLSCREEN
// when the backend draws a 3-vertex fullscreen rectlist.

out gl_PerVertex {
    vec4 gl_Position;
};

void main() {
    vec2 p = vec2(float((gl_VertexIndex << 1) & 2), float(gl_VertexIndex & 2));
    gl_Position = vec4(p * 2.0 - 1.0, 0.0, 1.0);
}
