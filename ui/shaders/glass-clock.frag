// Verso: clear refractive glass shaped by the clock's actual glyph alpha, not a rectangular pane.
#version 440
layout(location = 0) in vec2 qt_TexCoord0;
layout(location = 0) out vec4 fragColor;
layout(std140, binding = 0) uniform buf {
    mat4 qt_Matrix;
    float qt_Opacity;
    vec2 uSize;
    vec2 uLayerSize;
    float uPad;
    vec2 uLight;
    float uLightTheme;
    float uReflectionIntensity;
};
layout(binding = 1) uniform sampler2D source;
layout(binding = 2) uniform sampler2D glyphMask;
layout(binding = 3) uniform sampler2D environmentMap;

float maskAt(vec2 p) {
    vec2 uv = p / uSize;
    if (min(uv.x, uv.y) < 0.0 || max(uv.x, uv.y) > 1.0) return 0.0;
    return texture(glyphMask, uv).a;
}
float softMask(vec2 p) {
    // This is the height field of the glyph bevel, not a blur of the backdrop.
    float c = maskAt(p) * 4.0;
    c += maskAt(p + vec2(3.0, 0.0)) + maskAt(p - vec2(3.0, 0.0));
    c += maskAt(p + vec2(0.0, 3.0)) + maskAt(p - vec2(0.0, 3.0));
    c += (maskAt(p + vec2(3.0, 3.0)) + maskAt(p + vec2(-3.0, 3.0))
        + maskAt(p + vec2(3.0, -3.0)) + maskAt(p - vec2(3.0, 3.0))) * 0.5;
    return c / 10.0;
}
vec3 backdrop(vec2 p) { return texture(source, p / uLayerSize).rgb; }

void main() {
    vec2 p = qt_TexCoord0 * uLayerSize - vec2(uPad);
    float alpha = maskAt(p);
    float shadow = softMask(p - vec2(0.0, 1.4)) * (1.0 - alpha) * 0.24;
    if (alpha < 0.002) {
        fragColor = vec4(0.0, 0.0, 0.0, shadow) * qt_Opacity;
        return;
    }

    float left = softMask(p - vec2(1.6, 0.0));
    float right = softMask(p + vec2(1.6, 0.0));
    float top = softMask(p - vec2(0.0, 1.6));
    float bottom = softMask(p + vec2(0.0, 1.6));
    vec2 gradient = vec2(right - left, bottom - top);
    float edge = clamp(length(gradient) * 3.5, 0.0, 1.0);
    vec2 n = -gradient / max(length(gradient), 0.001);
    vec3 normal = normalize(vec3(n * edge * 1.6, 1.0));
    vec3 incident = vec3(0.0, 0.0, -1.0);
    vec3 transmitted = refract(incident, normal, 1.0 / 1.46);
    vec2 bend = transmitted.xy * 23.0;

    vec2 opticalCenter = uSize * 0.5;
    vec2 samplePoint = opticalCenter + (p - opticalCenter) / 1.055 + vec2(uPad) + bend;
    vec2 dispersion = n * edge * 0.56;
    vec3 sharp = vec3(backdrop(samplePoint + dispersion).r, backdrop(samplePoint).g, backdrop(samplePoint - dispersion).b);
    vec3 frosted = (backdrop(samplePoint + vec2(2.5, 0.0)) + backdrop(samplePoint - vec2(2.5, 0.0))
        + backdrop(samplePoint + vec2(0.0, 2.5)) + backdrop(samplePoint - vec2(0.0, 2.5))) * 0.25;
    vec3 col = mix(sharp, frosted, 0.15);

    vec2 light = normalize(uLight);
    float facing = dot(n, light);
    // Reflection is concentrated on the actual thin rim. Lighting the whole bevel
    // like a diffuse object makes transparent glass look like solid chrome.
    float inner = min(min(maskAt(p + vec2(1.05, 0.0)), maskAt(p - vec2(1.05, 0.0))),
        min(maskAt(p + vec2(0.0, 1.05)), maskAt(p - vec2(0.0, 1.05))));
    float rim = clamp((alpha - inner) * 1.65, 0.0, 1.0);
    float key = pow(max(facing, 0.0), 7.0);
    float counter = pow(max(-facing, 0.0), 9.0);
    float fresnel = 0.04 + 0.96 * pow(1.0 - normal.z, 5.0);
    // The middle transmits the image instead of painting a pale metallic face.
    // A low neutral reflection keeps the silhouette readable on a dark sky;
    // the sharp, moving glints and darker internal rim supply the thickness.
    // Reflect the actual scene in the convex digit. The full wallpaper provides
    // visible scenery even when the transmitted local crop is a nearly black sky.
    vec3 reflectedDirection = reflect(vec3(0.0, 0.0, -1.0), normal);
    vec2 environmentUV = vec2(0.5, 0.62) + reflectedDirection.xy * vec2(0.24, -0.055)
        + (p / uSize - vec2(0.5)) * vec2(0.14, 0.055);
    environmentUV = clamp(environmentUV, vec2(0.015), vec2(0.985));
    vec2 e = vec2(0.006, 0.008);
    vec3 reflectedScene = (texture(environmentMap, environmentUV + e).rgb
        + texture(environmentMap, environmentUV - e).rgb
        + texture(environmentMap, environmentUV + vec2(e.x, -e.y)).rgb
        + texture(environmentMap, environmentUV + vec2(-e.x, e.y)).rgb) * 0.25;
    float reflection = 1.25 * uReflectionIntensity * (mix(0.12, 0.08, uLightTheme) + fresnel * 0.15 + rim * 0.08);
    // The reflected environment is an illumination source, with more exposure
    // than the wallpaper's transmitted photograph. Preserve its colour/detail.
    vec3 reflectedLight = vec3(1.0) - exp(-reflectedScene * 4.5);
    col = mix(col, reflectedLight, reflection);
    col += vec3(0.91, 0.97, 1.0) * 1.25 * uReflectionIntensity * (rim * (0.38 + key * 0.57 + counter * 0.22)
        + edge * (key * 0.10 + counter * 0.035));
    col -= vec3(rim * max(-facing, 0.0) * 0.12 + edge * 0.018);
    col = clamp(col, 0.0, 1.0);
    fragColor = vec4(col * alpha, alpha + shadow * (1.0 - alpha)) * qt_Opacity;
}
