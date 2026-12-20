//!HOOK MAIN
//!BIND HOOKED
vec4 hook() {
    vec4 color = HOOKED_tex(HOOKED_pos);
    color.r = clamp(color.r * 1.18 + 0.04, 0.0, 1.0);
    color.g = clamp(color.g * 1.03, 0.0, 1.0);
    color.b = clamp(color.b * 0.82, 0.0, 1.0);
    return color;
}
