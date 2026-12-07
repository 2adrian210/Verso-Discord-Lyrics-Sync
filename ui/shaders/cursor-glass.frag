#version 440
layout(location = 0) in vec2 qt_TexCoord0;
layout(location = 0) out vec4 fragColor;
layout(std140, binding = 0) uniform buf {
    mat4 qt_Matrix;
    float qt_Opacity;
    vec2 uSize;
};
layout(binding = 1) uniform sampler2D source;

// A narrow, precise arrow. Its silhouette is a lens rather than a painted icon.
float pointerDistance(vec2 p) {
    const vec2 v[7] = vec2[7](vec2(8.0, 6.0), vec2(29.0, 19.6),
        vec2(20.2, 21.4), vec2(24.0, 30.2), vec2(20.8, 31.8),
        vec2(16.8, 22.8), vec2(9.0, 29.3));
    float distance2 = dot(p - v[0], p - v[0]);
    float signValue = 1.0;
    for (int i = 0, j = 6; i < 7; j = i, ++i) {
        vec2 edge = v[j] - v[i];
        vec2 offset = p - v[i];
        vec2 nearest = offset - edge * clamp(dot(offset, edge) / dot(edge, edge), 0.0, 1.0);
        distance2 = min(distance2, dot(nearest, nearest));
        bvec3 crossing = bvec3(p.y >= v[i].y, p.y < v[j].y,
                              edge.x * offset.y > edge.y * offset.x);
        if (all(crossing) || all(not(crossing))) signValue = -signValue;
    }
    return signValue * sqrt(distance2) - 0.08;
}

void main() {
    vec2 p = qt_TexCoord0 * uSize;
    float d = pointerDistance(p);
    float coverage = 1.0 - smoothstep(-0.55, 0.55, d);
    float shadowDistance = pointerDistance(p - vec2(0.1, 1.6));
    float shadow = exp(-max(shadowDistance, 0.0) * 0.78) * 0.25;
    shadow *= smoothstep(-0.6, 0.8, d);
    if (coverage < 0.001) {
        fragColor = vec4(vec3(0.025, 0.035, 0.045) * shadow, shadow) * qt_Opacity;
        return;
    }
    vec2 normal = normalize(vec2(pointerDistance(p + vec2(0.35, 0.0)) - pointerDistance(p - vec2(0.35, 0.0)),
                                pointerDistance(p + vec2(0.0, 0.35)) - pointerDistance(p - vec2(0.0, 0.35))) + vec2(0.0001));
    float rim = exp(-pow((d + 0.30) / 0.56, 2.0));
    float bevel = exp(-max(-d, 0.0) / 2.15);
    // Convex refraction and slight magnification sample the actual scene beneath.
    vec2 refracted = p + normal * bevel * 2.6 + (vec2(16.2, 18.8) - p) * 0.055;
    vec2 uv = clamp(refracted / uSize, vec2(0.0), vec2(1.0));
    vec2 dispersion = normal * bevel * 0.22 / uSize;
    vec3 transmitted;
    transmitted.r = texture(source, uv + dispersion).r;
    transmitted.g = texture(source, uv).g;
    transmitted.b = texture(source, uv - dispersion).b;
    float light = pow(max(dot(normal, normalize(vec2(-0.65, -0.76))), 0.0), 2.5);
    float darkSeam = exp(-pow((d + 1.13) / 0.58, 2.0));
    vec3 colour = transmitted * (1.0 - darkSeam * 0.19);
    colour = mix(colour, vec3(0.92, 0.97, 1.0), 0.05);
    colour += vec3(0.95, 0.98, 1.0) * rim * (0.38 + light * 0.60);
    // A small pearly shoulder reflection gives the glass thickness without filling it.
    float shoulder = exp(-pow((p.x - 11.3 - (p.y - 13.0) * 0.30) / 1.25, 2.0));
    colour += vec3(1.0) * shoulder * light * 0.12;
    float alpha = coverage * (0.73 + rim * 0.24);
    vec4 glass = vec4(min(colour, vec3(1.0)) * alpha, alpha);
    vec4 shade = vec4(vec3(0.025, 0.035, 0.045) * shadow, shadow);
    fragColor = (glass + shade * (1.0 - alpha)) * qt_Opacity;
}
