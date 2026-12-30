// Shadow of a box, or of the ring its stroke makes, everywhere but on what throws it.

// In design units.
struct Shadow {
    // Linear.
    color: vec4<f32>,
    // Of the box: top left, top right, bottom right, bottom left.
    radii: vec4<f32>,
    // Way to the right and down, standard deviation of the blur, spread.
    thrown: vec4<f32>,
    // How far the node reaches out of the box, width of the ring or 0 for a full box.
    shape: vec4<f32>,
}

@group(1) @binding(0) var<uniform> material: Shadow;

fn shade(
    point: vec2<f32>,
    size: vec2<f32>,
    drawn_radii: vec4<f32>,
    thrown: vec4<f32>,
    ring: f32,
    unit: f32,
) -> f32 {
    let radii = fitted(drawn_radii, size);
    let hole = size - 2.0 * ring;
    let is_ring = ring > 0.0 && min(hole.x, hole.y) > 0.0;
    let moved = point - thrown.xy;
    let sigma = thrown.z;
    let spread = thrown.w;
    var body = sharp(point, size, radii, unit);
    var shadow = soft(moved, size + 2.0 * spread, grown(radii, spread), sigma, unit);
    if is_ring {
        body -= sharp(point, hole, grown(radii, -ring), unit);
        shadow -= soft(moved, hole - 2.0 * spread, grown(radii, -ring - spread), sigma, unit);
    }
    // What throws the shadow lies over it. Where it covers half a pixel or less the shadow is whole,
    // or light would come through between the two.
    let cut = clamp(2.0 * body - 1.0, 0.0, 1.0);
    return clamp(shadow, 0.0, 1.0) * (1.0 - cut);
}

@fragment
fn fragment(in: Vertex) -> @location(0) vec4<f32> {
    let reach = material.shape.x;
    let unit = in.border.x / reach;
    let around = in.size / unit;
    let point = (in.uv - 0.5) * around;
    let size = around - 2.0 * reach;
    let share = shade(point, size, material.radii, material.thrown, material.shape.y, unit);
    return vec4<f32>(material.color.rgb, material.color.a * share);
}
