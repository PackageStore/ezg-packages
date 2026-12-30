// A group that is drawn in a picture of its own and fades as one.
struct Fade {
    ink: vec4<f32>,
    // Encoded brightness of what lies under the group, where its density is exact.
    ground: f32,
}

@group(1) @binding(0) var<uniform> fade: Fade;
@group(1) @binding(1) var picture: texture_2d<f32>;

@fragment
fn fragment(in: Vertex) -> @location(0) vec4<f32> {
    // The picture has the pixels of the screen, multiplied by their alpha.
    let texel = textureLoad(picture, vec2<i32>(in.uv * in.size), 0);
    let rgb = texel.rgb / max(texel.a, 0.001);
    let luma = dot(to_srgb(rgb), LUMA);
    let alpha = alpha_in_linear(luma, fade.ink.a, fade.ground);
    return vec4<f32>(rgb * fade.ink.rgb, texel.a * alpha);
}
