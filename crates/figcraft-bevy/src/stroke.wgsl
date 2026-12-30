// The stroke of a box in a linear gradient. `GradientStroke` of stroke.rs.

struct Stroke {
    // The box, and one that cuts the stroke.
    box: Clip,
    clip: Clip,
    // How far it reaches out of the box and into it, in pixels, and the encoded brightness of what lies
    // under it, where its density is exact.
    shape: vec4<f32>,
}

@group(1) @binding(0) var<uniform> stroke: Stroke;

// Share of a pixel in the ring from `outset` out of the box to `inset` into it. `point` is relative to
// the middle of the box.
fn in_ring(point: vec2<f32>, size: vec2<f32>, radii: vec4<f32>, outset: f32, inset: f32) -> f32 {
    let grown = select(vec4<f32>(0.0), radii + outset, radii > vec4<f32>(0.0));
    let outer = coverage(point, size + 2.0 * outset, grown, grown);
    let inner = coverage_within(point, size, vec4<f32>(inset), radii, radii);
    return max(outer - inner, 0.0);
}

@fragment
fn fragment(in: Vertex) -> @location(0) vec4<f32> {
    let point = (in.uv - 0.5) * in.size;
    let at = seen_from(stroke.box, point);
    let size = stroke.box.place.zw;
    let ring = in_ring(at, size, stroke.box.radii, stroke.shape.x, stroke.shape.y);
    let share = min(ring, left_by(stroke.clip, point));

    let color = gradient_at(at / size + 0.5);
    let alpha = alpha_in_linear(dot(color.rgb, LUMA), color.a, stroke.shape.z);
    return vec4<f32>(to_linear(color.rgb), alpha * share);
}
