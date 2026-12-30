// Colours along a line through a box. It stands in front of the shaders that read one. `Gradient` of
// gradient.rs.

struct Stop {
    // Encoded.
    color: vec4<f32>,
    // Only its first part, the position.
    place: vec4<f32>,
}

struct Gradient {
    // Its start and its slope, in parts of the box.
    run: vec4<f32>,
    // Only its first part, the number of stops.
    shape: vec4<f32>,
    stops: array<Stop, 16>,
}

@group(1) @binding(1) var<uniform> gradient: Gradient;

const LEAST = 0.000001;

// The encoded colour at `part` of the box, from its top left. FigCraft mixes encoded colours and their
// alpha, each on its own.
fn gradient_at(part: vec2<f32>) -> vec4<f32> {
    let position = dot(part - gradient.run.xy, gradient.run.zw);
    var color = gradient.stops[0].color;
    for (var next = 1; next < i32(gradient.shape.x); next++) {
        let start = gradient.stops[next - 1].place.x;
        let length = max(gradient.stops[next].place.x - start, LEAST);
        if position > start {
            let share = clamp((position - start) / length, 0.0, 1.0);
            color = mix(gradient.stops[next - 1].color, gradient.stops[next].color, share);
        }
    }
    return color;
}
