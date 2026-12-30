// What the shaders share. It stands in front of each of them.

// The part of `bevy_ui_render::ui_vertex_output` that they read.
struct Vertex {
    @location(0) uv: vec2<f32>,
    // Left, top, right, bottom, in pixels.
    @location(1) border: vec4<f32>,
    // Top left, top right, bottom right, bottom left.
    @location(2) radius_x: vec4<f32>,
    @location(3) radius_y: vec4<f32>,
    @location(4) @interpolate(flat) size: vec2<f32>,
}

// Share of a pixel inside the arc of one corner, which `inset` leads into the box from.
fn in_corner(inset: vec2<f32>, radius: vec2<f32>) -> f32 {
    if min(radius.x, radius.y) <= 0.0 || any(inset >= radius) {
        return 1.0;
    }
    let distance = (length((radius - inset) / radius) - 1.0) * min(radius.x, radius.y);
    return clamp(0.5 - distance, 0.0, 1.0);
}

// Share of a pixel inside the rounded box. `point` is relative to the middle of the box. An arc may
// be longer than half of a side, so every pixel asks all four.
fn coverage(point: vec2<f32>, size: vec2<f32>, radius_x: vec4<f32>, radius_y: vec4<f32>) -> f32 {
    let start = 0.5 * size + point;
    let end = 0.5 * size - point;
    let inside = min(min(start.x, start.y), min(end.x, end.y));
    let top = min(
        in_corner(start, vec2<f32>(radius_x.x, radius_y.x)),
        in_corner(vec2<f32>(end.x, start.y), vec2<f32>(radius_x.y, radius_y.y)),
    );
    let bottom = min(
        in_corner(end, vec2<f32>(radius_x.z, radius_y.z)),
        in_corner(vec2<f32>(start.x, end.y), vec2<f32>(radius_x.w, radius_y.w)),
    );
    return min(clamp(0.5 + inside, 0.0, 1.0), min(top, bottom));
}

// Share of a pixel inside the border of the rounded box.
fn coverage_within(
    point: vec2<f32>,
    size: vec2<f32>,
    border: vec4<f32>,
    radius_x: vec4<f32>,
    radius_y: vec4<f32>,
) -> f32 {
    let middle = 0.5 * (border.xy - border.zw);
    let inner_x = max(radius_x - border.xzzx, vec4<f32>(0.0));
    let inner_y = max(radius_y - border.yyww, vec4<f32>(0.0));
    return coverage(point - middle, size - border.xy - border.zw, inner_x, inner_y);
}

// A box with round corners that cuts what is drawn in it.
struct Clip {
    // Corners of what is drawn, for those that Bevy makes smaller. In the order of `radii`.
    own: vec4<f32>,
    // Columns of the matrix from the axes of what is drawn to those of the box.
    turn: vec4<f32>,
    // Middle of what is drawn relative to that of the box, then the size of the box. Without a size
    // it cuts nothing.
    place: vec4<f32>,
    // Top left, top right, bottom right, bottom left.
    radii: vec4<f32>,
}

// `point`, which is relative to the middle of what is drawn, relative to that of the box.
fn seen_from(clip: Clip, point: vec2<f32>) -> vec2<f32> {
    return clip.place.xy + clip.turn.xy * point.x + clip.turn.zw * point.y;
}

// Share of the pixel at `point` that the box leaves. `point` is relative to the middle of what is
// drawn.
fn left_by(clip: Clip, point: vec2<f32>) -> f32 {
    if clip.place.z <= 0.0 {
        return 1.0;
    }
    return coverage(seen_from(clip, point), clip.place.zw, clip.radii, clip.radii);
}

const LUMA = vec3<f32>(0.2126, 0.7152, 0.0722);

fn to_linear(c: vec3<f32>) -> vec3<f32> {
    let curve = pow((max(c, vec3<f32>(0.0)) + 0.055) / 1.055, vec3<f32>(2.4));
    return select(curve, c / 12.92, c <= vec3<f32>(0.04045));
}

fn to_srgb(c: vec3<f32>) -> vec3<f32> {
    let curve = 1.055 * pow(max(c, vec3<f32>(0.0)), vec3<f32>(1.0 / 2.4)) - 0.055;
    return select(curve, c * 12.92, c <= vec3<f32>(0.0031308));
}

// `veil_alpha_for_linear` of figcraft-bevy-schema. A test compares the two.
fn alpha_in_linear(luma: f32, alpha: f32, ground: f32) -> f32 {
    let mixed = mix(ground, luma, alpha);
    let linear = to_linear(vec3<f32>(ground, luma, mixed));
    let reach = linear.x - linear.y;
    if abs(reach) < 0.0001 {
        return alpha;
    }
    return clamp((linear.x - linear.z) / reach, 0.0, 1.0);
}
