// Part of an ellipse that fills the node, or of a ring in it. `ArcSpec` of figcraft-bevy-schema.

struct Arc {
    // Linear.
    color: vec4<f32>,
    // Angle of its middle, half of its sweep, radius of the hole as a share of the outer one.
    shape: vec4<f32>,
    clip: Clip,
}

@group(1) @binding(0) var<uniform> material: Arc;

const TAU = 6.2831855;
const LEAST = 0.000001;

// Share of a pixel inside an ellipse. `point` is relative to its middle.
fn in_ellipse(point: vec2<f32>, radii: vec2<f32>) -> f32 {
    let at = point / radii;
    let out = length(at);
    // How fast `out` grows by the pixel.
    let slope = length(at / radii) / max(out, LEAST);
    return clamp(0.5 - (out - 1.0) / max(slope, LEAST), 0.0, 1.0);
}

// Share of a pixel between the two ends of the sweep: `reach` to either side of `middle`. It adds what
// both ends leave of a pixel, so a full turn has no seam and a narrow one no full pixel.
fn in_sweep(point: vec2<f32>, radii: vec2<f32>, middle: f32, reach: f32) -> f32 {
    let far = length(point);
    // The tip, where `atan2` may have no value.
    if far < 0.5 {
        return 2.0 * reach / TAU;
    }
    let at = point / radii;
    let turned = atan2(at.y, at.x) - middle;
    let away = abs(turned - TAU * round(turned / TAU));
    // Pixels that a radian is wide here.
    let width = dot(at, at) * radii.x * radii.y / far;
    let start = away * width - 0.5;
    let end = start + 1.0;
    let near_end = min(end, reach * width) - max(start, -reach * width);
    let far_end = end - (TAU - reach) * width;
    return clamp(max(near_end, 0.0) + max(far_end, 0.0), 0.0, 1.0);
}

fn in_arc(point: vec2<f32>, size: vec2<f32>, shape: vec4<f32>) -> f32 {
    let radii = 0.5 * size;
    var share = in_ellipse(point, radii);
    if shape.z > 0.0 {
        share = max(share - in_ellipse(point, radii * shape.z), 0.0);
    }
    return share * in_sweep(point, radii, shape.x, shape.y);
}

@fragment
fn fragment(in: Vertex) -> @location(0) vec4<f32> {
    let point = (in.uv - 0.5) * in.size;
    let share = min(in_arc(point, in.size, material.shape), left_by(material.clip, point));
    return vec4<f32>(material.color.rgb, material.color.a * share);
}
