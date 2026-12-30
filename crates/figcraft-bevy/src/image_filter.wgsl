// `ImageFilterSpec` of figcraft-bevy-schema on the GPU. A test compares the two.

struct Filter {
    // Linear, times the filtered picture.
    color: vec4<f32>,
    // Shown part of the picture in texels: left, top, right, bottom. All 0 for the whole of it.
    rect: vec4<f32>,
    // Exposure, contrast, saturation, temperature.
    grade: vec4<f32>,
    // Tint, highlights, shadows.
    tone: vec4<f32>,
    clip: Clip,
}

@group(1) @binding(0) var<uniform> material: Filter;
@group(1) @binding(1) var picture: texture_2d<f32>;
@group(1) @binding(2) var picture_sampler: sampler;

// Rows, so the vector stands on the left.
const RGB_TO_LMS = mat3x3<f32>(
    vec3<f32>(0.41222146, 0.53633255, 0.051445995),
    vec3<f32>(0.2119035, 0.6806995, 0.10739696),
    vec3<f32>(0.08830246, 0.28171885, 0.6299787),
);
const LMS_TO_RGB = mat3x3<f32>(
    vec3<f32>(4.0767417, -3.3077116, 0.23096994),
    vec3<f32>(-1.268438, 2.6097574, -0.34131938),
    vec3<f32>(-0.0041960863, -0.7034186, 1.7076147),
);
const SHOULDER = 1.1666667;
const STOPS = 6.0;
const BALANCE = 0.15;
const TONE = 0.3;

fn expose(rgb: vec3<f32>, exposure: f32) -> vec3<f32> {
    if exposure == 0.0 {
        return rgb;
    }
    let gain = exp2(STOPS * exposure * SHOULDER);
    let lms = pow(max(to_linear(rgb) * RGB_TO_LMS, vec3<f32>(0.0)), vec3<f32>(SHOULDER));
    let exposed = pow(gain * lms / (1.0 + (gain - 1.0) * lms), vec3<f32>(1.0 / SHOULDER));
    return to_srgb(clamp(exposed * LMS_TO_RGB, vec3<f32>(0.0), vec3<f32>(1.0)));
}

// Takes and returns encoded sRGB.
fn filtered(rgb: vec3<f32>, grade: vec4<f32>, tone: vec4<f32>) -> vec3<f32> {
    let contrasted = 0.5 + (expose(rgb, grade.x) - 0.5) * (1.0 + grade.y);
    let grey = vec3<f32>(dot(contrasted, LUMA));
    let saturated = grey + (contrasted - grey) * (1.0 + grade.z);
    let balanced = saturated + BALANCE * vec3<f32>(grade.w, tone.x, -grade.w);
    let light = clamp(dot(balanced, LUMA), 0.0, 1.0);
    let dark = 1.0 - light;
    let shift = TONE * (tone.y * light * light + tone.z * dark * dark);
    return clamp(balanced + shift, vec3<f32>(0.0), vec3<f32>(1.0));
}

@fragment
fn fragment(in: Vertex) -> @location(0) vec4<f32> {
    let texels = vec2<f32>(textureDimensions(picture));
    let whole = material.rect.z <= material.rect.x;
    let rect = select(material.rect, vec4<f32>(0.0, 0.0, texels), whole);
    let texel = textureSample(picture, picture_sampler, mix(rect.xy, rect.zw, in.uv) / texels);

    var rgb = texel.rgb;
    if any(material.grade != vec4<f32>(0.0)) || any(material.tone != vec4<f32>(0.0)) {
        rgb = to_linear(filtered(to_srgb(rgb), material.grade, material.tone));
    }
    let point = (in.uv - 0.5) * in.size;
    let is_clipped = material.clip.place.z > 0.0;
    let radius_x = select(in.radius_x, material.clip.own, is_clipped);
    let radius_y = select(in.radius_y, material.clip.own, is_clipped);
    let own = coverage_within(point, in.size, in.border, radius_x, radius_y);
    let share = min(own, left_by(material.clip, point));
    return vec4<f32>(rgb, texel.a * share) * material.color;
}
