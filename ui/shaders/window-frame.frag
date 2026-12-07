#version 440
layout(location = 0) in vec2 qt_TexCoord0;
layout(location = 0) out vec4 fragColor;
layout(std140, binding = 0) uniform buf {
    mat4 qt_Matrix;
    float qt_Opacity;
    vec2 uSize;
    float uRadius;
    float uReflectionIntensity;
};
layout(binding = 1) uniform sampler2D source;
vec3 sceneAt(vec2 pixel) { return texture(source, clamp(pixel / uSize, vec2(0.0), vec2(1.0))).rgb; }
void main() {
    vec2 pixel = qt_TexCoord0 * uSize;
    vec2 p = pixel - uSize * 0.5;
    vec2 q = abs(p) - (uSize * 0.5 - vec2(uRadius + 0.5));
    float d = length(max(q, 0.0)) + min(max(q.x, q.y), 0.0) - uRadius;
    // Only the thin perimeter samples the wallpaper; the interior costs no texture fetches.
    if (d > 1.0 || d < -4.5) { fragColor = vec4(0.0); return; }
    float depth = max(-d, 0.0);
    vec2 normal = (max(q.x, q.y) > 0.0)
        ? normalize(sign(p) * max(q, vec2(0.0001)))
        : (q.x > q.y ? vec2(sign(p.x), 0.0) : vec2(0.0, sign(p.y)));
    float roll = sin(clamp(depth / 4.5, 0.0, 1.0) * 3.14159265);
    vec2 refracted = pixel - normal * (2.0 + 7.0 * roll);
    vec2 dispersion = normal * roll * 0.45;
    vec3 sharp = vec3(sceneAt(refracted + dispersion).r, sceneAt(refracted).g, sceneAt(refracted - dispersion).b);
    vec3 blur = (sceneAt(refracted + vec2(2.5,0.0)) + sceneAt(refracted - vec2(2.5,0.0))
        + sceneAt(refracted + vec2(0.0,2.5)) + sceneAt(refracted - vec2(0.0,2.5))) * 0.25;
    vec3 col = mix(sharp, blur, 0.15);
    float facing = dot(normal, normalize(vec2(-0.4,-0.9)));
    float highlight = pow(max(facing,0.0),6.0) + 0.45 * pow(max(-facing,0.0),8.0);
    float rim = exp(-depth * 1.45);
    col += vec3(0.82,0.92,1.0) * 1.25 * uReflectionIntensity * (highlight * rim * 0.48 + roll * 0.055);
    float coverage = (1.0 - smoothstep(-0.5,0.75,d)) * (1.0 - smoothstep(2.7,4.5,depth));
    fragColor = vec4(clamp(col,0.0,1.0) * coverage, coverage) * qt_Opacity;
}
