#version 440
layout(location = 0) in vec2 qt_TexCoord0;
layout(location = 0) out vec4 fragColor;
layout(std140, binding = 0) uniform buf {
    mat4 qt_Matrix;
    float qt_Opacity;
    vec2 uSize;
    float uRadius;
};
layout(binding = 1) uniform sampler2D source;
void main() {
    vec2 p = qt_TexCoord0 * uSize - uSize * 0.5;
    vec2 q = abs(p) - (uSize * 0.5 - vec2(uRadius));
    float d = length(max(q, 0.0)) + min(max(q.x, q.y), 0.0) - uRadius;
    float coverage = 1.0 - smoothstep(-0.75, 0.75, d);
    fragColor = texture(source, qt_TexCoord0) * coverage * qt_Opacity;
}
