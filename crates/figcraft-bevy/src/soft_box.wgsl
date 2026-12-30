// Boxes with round corners and a soft edge. It stands in front of the shaders of shadows.

const ROWS = 12;
const SQRT_2 = 1.4142135;
const SQRT_TAU = 2.5066283;
// Share of a blur within three deviations.
const IN_REACH = 0.9973;

// Within 0.0005 of the error function.
fn erf(x: vec2<f32>) -> vec2<f32> {
    let a = abs(x);
    let b = 1.0 + (0.278393 + (0.230389 + (0.000972 + 0.078108 * a) * a) * a) * a;
    let c = b * b;
    return sign(x) * (1.0 - 1.0 / (c * c));
}

// `fitted_radii` of figcraft-bevy-schema. A test compares the two.
fn fitted(radii: vec4<f32>, size: vec2<f32>) -> vec4<f32> {
    // At the top, on the right, at the bottom, on the left.
    let sides = size.xyxy / max(radii + radii.yzwx, vec4<f32>(0.001));
    return radii * min(1.0, min(min(sides.x, sides.y), min(sides.z, sides.w)));
}

// Left and right end of the rounded box at the height `y` from its middle.
fn ends(y: f32, size: vec2<f32>, radii: vec4<f32>) -> vec2<f32> {
    let inset = 0.5 * size.y + vec4<f32>(y, y, -y, -y);
    let up = max(radii - inset, vec4<f32>(0.0));
    let lost = radii - sqrt(max(radii * radii - up * up, vec4<f32>(0.0)));
    return vec2<f32>(max(lost.x, lost.w) - 0.5 * size.x, 0.5 * size.x - max(lost.y, lost.z));
}

// Share of the light a blurred box takes at `point`, which is relative to its middle.
fn blurred(point: vec2<f32>, size: vec2<f32>, radii: vec4<f32>, sigma: f32) -> f32 {
    let inset = 0.5 * size - abs(point);
    let arc = max(max(radii.x, radii.y), max(radii.z, radii.w));
    if max(inset.x, inset.y) >= arc + 3.0 * sigma {
        // No arc is near, and without one the two directions are apart.
        let far = erf((0.5 * size - point) / (SQRT_2 * sigma));
        let near = erf((-0.5 * size - point) / (SQRT_2 * sigma));
        let part = 0.5 * (far - near);
        return part.x * part.y;
    }
    let top = clamp(point.y - 3.0 * sigma, -0.5 * size.y, 0.5 * size.y);
    let bottom = clamp(point.y + 3.0 * sigma, -0.5 * size.y, 0.5 * size.y);
    let height = (bottom - top) / f32(ROWS);
    var sum = 0.0;
    for (var i = 0; i < ROWS; i++) {
        let y = top + height * (f32(i) + 0.5);
        let across = erf((ends(y, size, radii) - point.x) / (SQRT_2 * sigma));
        let along = (y - point.y) / sigma;
        sum += exp(-0.5 * along * along) * 0.5 * (across.y - across.x);
    }
    return sum * height / (IN_REACH * SQRT_TAU * sigma);
}

// `unit` is a design unit in pixels.
fn sharp(point: vec2<f32>, size: vec2<f32>, radii: vec4<f32>, unit: f32) -> f32 {
    return coverage(point * unit, size * unit, radii * unit, radii * unit);
}

fn soft(point: vec2<f32>, size: vec2<f32>, radii: vec4<f32>, sigma: f32, unit: f32) -> f32 {
    if min(size.x, size.y) <= 0.0 {
        return 0.0;
    }
    if sigma * unit < 0.5 {
        return sharp(point, size, radii, unit);
    }
    return blurred(point, size, radii, sigma);
}

// A sharp corner stays sharp.
fn grown(radii: vec4<f32>, by: f32) -> vec4<f32> {
    return select(max(radii + by, vec4<f32>(0.0)), vec4<f32>(0.0), radii <= vec4<f32>(0.0));
}
