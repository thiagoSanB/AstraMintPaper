//!HOOK MAIN
//!BIND HOOKED
vec4 hook() {
    vec4 color = HOOKED_tex(HOOKED_pos);
    color.r = clamp(color.r * 0.80, 0.0, 1.0);
    color.g = clamp(color.g * 1.02, 0.0, 1.0);
    color.b = clamp(color.b * 1.22 + 0.05, 0.0, 1.0);
    return color;
}
