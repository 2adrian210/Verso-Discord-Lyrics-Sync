// Verso: directional viscous drag and isolated touch-driven capillary packets.
#version 440
layout(location = 0) in vec2 qt_TexCoord0;
layout(location = 0) out vec4 fragColor;
layout(std140, binding = 0) uniform buf {
    mat4 qt_Matrix;
    float qt_Opacity;
    vec2 uSize;
    float uRadius;
    float uEnergy;
    float uTime;
    vec2 uDirection;
    float uClip;
    vec2 uDrag;
    vec2 uGrip;
    vec4 uTap0;
    vec4 uTap1;
    vec4 uTap2;
    float uWaveIntensity;
};
layout(binding = 1) uniform sampler2D source;

float roundedDistance(vec2 p) {
    vec2 q = abs(p - uSize * 0.5) - (uSize * 0.5 - vec2(uRadius));
    return length(max(q, 0.0)) + min(max(q.x, q.y), 0.0) - uRadius;
}
float bump(float x, float center, float width) {
    float q = (x - center) / width;
    return exp(-q * q);
}

bool tapActive(vec4 tap) {
    return tap.w > 0.0 && tap.z >= 0.0 && tap.z < 1.5;
}

// The slope of a finite capillary packet bends the complete scene underneath it.
// Its origin is a single pointer press; dragging never emits another packet.
vec3 touchPacket(vec2 pixel, vec4 tap) {
    if (!tapActive(tap)) return vec3(0.0);
    vec2 delta = pixel - tap.xy;
    float distance = length(delta);
    float wavelength = 42.0 + tap.z * 7.0;
    float q = (distance - 260.0 * tap.z) / wavelength;
    float damping = exp(-tap.z * 2.6) * (1.0 - smoothstep(0.8, 1.5, tap.z));
    float envelope = exp(-q * q * 0.78) * damping;
    float phase = q * 6.2831853;
    float amplitude = clamp(tap.w, 0.0, 1.8) * 1.25 * smoothstep(0.0, 0.055, tap.z);
    float height = amplitude * envelope * sin(phase);
    float slope = amplitude * envelope / wavelength
        * (6.2831853 * cos(phase) - 1.56 * q * sin(phase));
    return vec3(height, delta / max(distance, 1.0) * slope);
}

// This is the inverse of a soft material displacement, so the whole raster —
// the rim, artwork, icons and ink — stretches together without a detached outline.
vec2 materialPosition(vec2 pixel, vec2 lag, vec2 dir, float energy) {
    vec2 uv = pixel / uSize;
    vec2 grip = clamp(uGrip, vec2(0.025), vec2(0.975)) * uSize;
    vec2 side = vec2(-dir.y, dir.x);
    vec2 normalized = (pixel - uSize * 0.5) / (uSize * 0.5);
    vec2 fromGrip = (pixel - grip) / (uSize * vec2(0.64, 0.78));
    float attached = exp(-dot(fromGrip, fromGrip) * 11.0);
    float clip = step(0.5, uClip);
    float reach = 69.0;
    // Reserve space only at the loose rim. The body isn't scaled down: the
    // contact stays put, the middle slips, and unequal lobes trail behind it.
    float leftRoom = (2.0 * energy + max(lag.x, 0.0) * 0.98) * clip;
    float rightRoom = (2.0 * energy + max(-lag.x, 0.0) * 0.98) * clip;
    float topRoom = (2.0 * energy + max(lag.y, 0.0) * 0.98) * clip;
    float bottomRoom = (12.0 * energy + max(-lag.y, 0.0) * 0.98) * clip;
    float freeEdge = 1.0 - attached * 0.92;
    vec2 p = pixel;
    p.x -= leftRoom * exp(-max(pixel.x, 0.0) / reach) * freeEdge;
    p.x += rightRoom * exp(-max(uSize.x - pixel.x, 0.0) / reach) * freeEdge;
    p.y -= topRoom * exp(-max(pixel.y, 0.0) / reach) * freeEdge;
    p.y += bottomRoom * exp(-max(uSize.y - pixel.y, 0.0) / reach) * freeEdge;

    float d = roundedDistance(pixel);
    float rim = exp(-max(-d, 0.0) / 80.0);
    float trailing = 1.0 - smoothstep(-0.80, 0.28, dot(normalized, dir));
    float across = dot(normalized, side);
    float lobes = bump(across, 0.46, 0.26) + bump(across, -0.38, 0.21) * 0.50;
    float loose = (0.075 + rim * (0.42 + trailing * lobes * 0.82)) * (1.0 - attached * 0.96);
    p += lag * loose;
    // Opposing transverse deformation keeps the outline jelly-like rather than
    // scaling the scene. It carries alpha, the border and the foreground together.
    p += vec2(-normalized.x * lag.y, normalized.y * lag.x)
        * rim * (1.0 - attached) * 0.13;

    // Gravity gives the lower free edge pendulous, unequal ends. These drain
    // into their neck during relaxation, without a travelling ring or time oscillation.
    float bottom = exp(-max(uSize.y - pixel.y, 0.0) / 56.0);
    float gripX = clamp(uGrip.x, 0.15, 0.85);
    float drops = bump(uv.x, mix(0.29, gripX, 0.30), 0.093)
                + 0.68 * bump(uv.x, 0.74, 0.064)
                + 0.24 * bump(uv.x, 0.12, 0.050);
    float gravity = (8.0 + min(length(lag), 36.0) * 0.31) * energy;
    float drain = 0.68 + 0.32 * (1.0 - exp(-max(uTime, 0.0) * 5.5));
    p.y -= bottom * drops * gravity * drain;
    return p;
}

void main() {
    vec2 pixel = qt_TexCoord0 * uSize;
    float energy = clamp(uEnergy, 0.0, 1.0);
    bool dragging = energy >= 0.001;
    bool touching = tapActive(uTap0) || tapActive(uTap1) || tapActive(uTap2);
    if (!dragging && !touching) {
        float coverage = uClip < 0.5 ? 1.0 : 1.0 - smoothstep(-0.75, 0.75, roundedDistance(pixel));
        fragColor = texture(source, qt_TexCoord0) * coverage * qt_Opacity;
        return;
    }
    vec2 p = pixel;
    vec2 lag = vec2(0.0);
    vec2 dir = vec2(1.0, 0.0);
    if (dragging) {
        lag = clamp(uDrag, vec2(-36.0), vec2(36.0));
        if (length(lag) < 0.05) lag = uDirection * energy * 25.0;
        dir = length(lag) > 0.001 ? normalize(lag) : vec2(1.0, 0.0);
        // A maximized window retains its screen edge and uses a smaller internal slip.
        lag *= mix(0.20, 1.0, step(0.5, uClip));
        p = materialPosition(pixel, lag, dir, energy);
    }
    float d = roundedDistance(p);
    float coverage = uClip < 0.5 ? 1.0 : 1.0 - smoothstep(-0.75, 0.75, d);
    if (coverage < 0.001) { fragColor = vec4(0.0); return; }

    vec3 wave = vec3(0.0);
    if (touching) {
        wave = touchPacket(p, uTap0) + touchPacket(p, uTap1) + touchPacket(p, uTap2);
    }
    vec2 refraction = wave.yz * 17.0;
    refraction *= min(1.0, 2.5 / max(length(refraction), 0.001));
    refraction *= uWaveIntensity;
    vec2 texel = clamp((p + refraction) / uSize, vec2(0.0), vec2(1.0));
    vec4 colour = texture(source, texel);
    // A single stretched optical seam follows the neck of the flowing material.
    // It is tied to the displacement gradient, not to a circle or a moving timer.
    if (dragging) {
        vec2 dx = materialPosition(pixel + vec2(1.0, 0.0), lag, dir, energy) - p;
        vec2 dy = materialPosition(pixel + vec2(0.0, 1.0), lag, dir, energy) - p;
        float stretch = clamp(abs(length(dx) - 1.0) + abs(length(dy) - 1.0), 0.0, 0.35);
        float rim = exp(-abs(d) * 1.4);
        colour.rgb += vec3(0.78, 0.90, 1.0) * energy * (stretch * 0.035 + rim * 0.048) * colour.a;
    }
    if (touching) {
        float crestLight = clamp(dot(wave.yz, normalize(vec2(-0.35, -0.94))) * 0.065, -0.025, 0.032);
        colour.rgb = max(vec3(0.0), colour.rgb + vec3(0.82, 0.93, 1.0) * crestLight * uWaveIntensity * colour.a);
    }
    fragColor = colour * coverage * qt_Opacity;
}
