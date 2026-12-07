// Expand the layer's output quad so its transparent capture margin is usable by viscous lobes.
#version 440
layout(location = 0) in vec4 qt_Vertex;
layout(location = 1) in vec2 qt_MultiTexCoord0;
layout(location = 0) out vec2 qt_TexCoord0;
layout(std140, binding = 0) uniform buf {
    mat4 qt_Matrix;
    float qt_Opacity;
    vec2 uSize;
    vec2 uPanelSize;
    float uPad;
    vec2 uDrag;
    vec2 uGrip;
    float uRelease;
    vec2 uJelly;
};
void main() {
    qt_TexCoord0 = qt_MultiTexCoord0;
    vec2 expanded = qt_Vertex.xy / max(uPanelSize, vec2(1.0)) * uSize - vec2(uPad);
    gl_Position = qt_Matrix * vec4(expanded, qt_Vertex.z, qt_Vertex.w);
}
