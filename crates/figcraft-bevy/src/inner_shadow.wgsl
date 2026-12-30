// Shadows that the outline of a box throws into it. `InnerShadows` of inner_shadow.rs.

// In design units.
struct Throw {
    // Encoded.
    color: vec4<f32>,
    // Way to the right and down, standard deviation of the blur, spread.
    way: vec4<f32>,
}

struct Shadows {
    // What cuts them, with the corners of the box.
    clip: Clip,
    // A design unit in pixels, then the number of shadows.
    shape: vec4<f32>,
    // Bottom first.
    each: array<Throw, 8>,
}

@group(1) @binding(0) var<uniform> shadows: Shadows;

// Share of the shadow at `point`, which is relative to the middle of the box. The light falls through
// a hole of the shape of the box.
fn shade(
    point: vec2<f32>,
    size: vec2<f32>,
    radii: vec4<f32>,
    way: vec4<f32>,
    unit: f32,
) -> f32 {
    let hole = size - 2.0 * way.w;
    let light = soft(point - way.xy, hole, grown(radii, -way.w), way.z, unit);
    return 1.0 - clamp(light, 0.0, 1.0);
}

// Linear colour and alpha that show over `ground` what FigCraft shows of `ink`: it mixes encoded
// values. `ink` is encoded and multiplied by its alpha.
fn over(ink: vec4<f32>, ground: vec3<f32>) -> vec4<f32> {
    if ink.a <= 0.0 {
        return vec4<f32>(0.0);
    }
    let under = to_linear(ground);
    let wanted = to_linear(ground * (1.0 - ink.a) + ink.rgb);
    let usual = alpha_in_linear(dot(ink.rgb, LUMA) / ink.a, ink.a, dot(ground, LUMA));
    // With less of it, one channel would have to be darker than black or lighter than white.
    let darker = 1.0 - wanted / max(under, vec3<f32>(LEAST));
    let lighter = (wanted - under) / max(1.0 - under, vec3<f32>(LEAST));
    let least = max(darker, lighter);
    let alpha = clamp(max(usual, max(least.x, max(least.y, least.z))), LEAST, 1.0);
    let color = (wanted - under * (1.0 - alpha)) / alpha;
    return vec4<f32>(clamp(color, vec3<f32>(0.0), vec3<f32>(1.0)), alpha);
}

@fragment
fn fragment(in: Vertex) -> @location(0) vec4<f32> {
    let point = (in.uv - 0.5) * in.size;
    let radii = shadows.clip.own;
    let own = coverage_within(point, in.size, in.border, radii, radii);
    let share = min(own, left_by(shadows.clip, point));

    let unit = shadows.shape.x;
    var ink = vec4<f32>(0.0);
    for (var i = 0; i < i32(shadows.shape.y); i++) {
        let color = shadows.each[i].color;
        let way = shadows.each[i].way;
        let alpha = color.a * shade(point / unit, in.size / unit, radii / unit, way, unit);
        ink = ink * (1.0 - alpha) + vec4<f32>(color.rgb, 1.0) * alpha;
    }
    let shown = over(ink, gradient_at(in.uv).rgb);
    return vec4<f32>(shown.rgb, shown.a * share);
}
