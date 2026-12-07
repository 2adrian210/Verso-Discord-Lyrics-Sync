// Verso: a spatially varying viscous pull of the complete panel raster.
// The contact is held, the opposite edge trails, and rounded bottom lobes sag under gravity.
#version 440
layout(location = 0) in vec2 qt_TexCoord0;
layout(location = 0) out vec4 fragColor;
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
layout(binding = 1) uniform sampler2D source;

float gaussian(float x) { return exp(-x * x); }

vec2 viscousOffset(vec2 p) {
    float lengthDrag = min(length(uDrag), 80.0);
    if (lengthDrag + length(uJelly) < 0.01) return vec2(0.0);
    vec2 direction = lengthDrag > 0.001 ? normalize(uDrag) : normalize(uJelly + vec2(0.0001));
    vec2 drag = direction * lengthDrag;
    vec2 side = vec2(-direction.y, direction.x);
    float force = smoothstep(0.0, 62.0, lengthDrag);
    vec2 size = max(uPanelSize, vec2(1.0));
    vec2 grip = clamp(uGrip, vec2(0.0), size);

    float borderDistance = max(min(min(p.x, size.x - p.x), min(p.y, size.y - p.y)), 0.0);
    float edge = gaussian(borderDistance / 17.0);
    vec2 contactDelta = (p - grip) / vec2(min(78.0, size.x * 0.24), min(96.0, size.y * 0.26));
    float contact = exp(-dot(contactDelta, contactDelta));
    vec2 centred = (p - size * 0.5) / max(size * 0.5, vec2(1.0));
    float trailing = smoothstep(-0.25, 0.75, dot(centred, -direction));

    // Text in the body moves a few pixels. The silhouette, especially behind the grip,
    // moves much further, so the panel stretches locally rather than scaling as a rectangle.
    vec2 offset = -drag * (0.043 + edge * (0.075 + 0.38 * trailing)) * (1.0 - contact * 0.95);
    float lateral = dot(p - grip, side);
    offset -= side * lateral * (0.09 * contact * edge * force);

    // Two broad, connected lobes stretch the trailing lower rim down. No periodic wave,
    // noise or radial packet is involved: the shape depends on the actual drag vector.
    float tailX = clamp(grip.x - direction.x * size.x * 0.22, 38.0, max(38.0, size.x - 38.0));
    float secondX = clamp(tailX + (direction.x >= 0.0 ? 1.0 : -1.0) * size.x * 0.19,
                          32.0, max(32.0, size.x - 32.0));
    float bottom = gaussian((p.y - size.y) / 44.0);
    float lobe0 = gaussian((p.x - tailX) / 31.0);
    float lobe1 = gaussian((p.x - secondX) / 40.0);
    float gravity = force * (0.62 + abs(direction.x) * 0.38) * (0.82 + clamp(uRelease, 0.0, 1.0) * 0.18);
    offset.y += bottom * gravity * (17.0 * lobe0 + 10.0 * lobe1);
    offset.y += bottom * edge * force * max(drag.y, 0.0) * 0.27 * (0.75 * lobe0 + 0.4 * lobe1);
    // A nonuniform, approximately volume-preserving jelly mode. The complete RGBA
    // perimeter bulges on the loose side while the grip compresses, then springs back.
    // Its small body contribution keeps type and control positions easy to follow.
    float freeRim = edge * (1.0 - contact * 0.88);
    vec2 elastic = vec2(uJelly.x * (0.055 + freeRim * (0.65 + centred.y * 0.28)),
                        uJelly.y * (0.055 + freeRim * (0.72 - centred.x * 0.24)));
    elastic += vec2(-centred.x * uJelly.y, centred.y * uJelly.x) * freeRim * 0.26;
    offset += elastic;
    return clamp(offset, vec2(-38.0), vec2(38.0));
}

void main() {
    if (length(uDrag) + length(uJelly) < 0.01) {
        fragColor = texture(source, qt_TexCoord0) * qt_Opacity;
        return;
    }
    vec2 outputPoint = qt_TexCoord0 * uSize - vec2(uPad);
    vec2 sourcePoint = outputPoint;
    // A damped inverse map remains stable at the stretched rim. It advects the whole
    // RGBA panel, including its existing glass border, alpha and foreground controls.
    for (int i = 0; i < 7; ++i) {
        vec2 residual = outputPoint - (sourcePoint + viscousOffset(sourcePoint));
        sourcePoint += clamp(residual * 0.43, vec2(-18.0), vec2(18.0));
    }
    vec2 uv = (sourcePoint + vec2(uPad)) / uSize;
    if (min(uv.x, uv.y) < 0.0 || max(uv.x, uv.y) > 1.0) {
        fragColor = vec4(0.0);
        return;
    }
    fragColor = texture(source, uv) * qt_Opacity;
}
