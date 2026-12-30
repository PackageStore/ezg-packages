//! Shadows in boxes as FigCraft draws them.

use wesl::syntax::TranslationUnit;

use figcraft_bevy::schema::{linear_to_srgb, srgb_to_linear};

use super::{number, runnable};

pub const INNER_SHADOW: &str = concat!(
    include_str!("../../src/rounded_box.wgsl"),
    include_str!("../../src/soft_box.wgsl"),
    include_str!("../../src/gradient.wgsl"),
    include_str!("../../src/inner_shadow.wgsl")
);

/// `shade` in a box of 200 × 120. `way` is the offset, the deviation and the spread.
fn shade(shader: &TranslationUnit, radii: [f32; 4], way: [f32; 4], [x, y]: [f32; 2]) -> f32 {
    let ([a, b, c, d], [right, down, sigma, spread]) = (radii, way);
    number(
        shader,
        &format!(
            "shade(vec2<f32>({x:?}, {y:?}), vec2<f32>(200.0, 120.0), \
             vec4<f32>({a:?}, {b:?}, {c:?}, {d:?}), \
             vec4<f32>({right:?}, {down:?}, {sigma:?}, {spread:?}), 1.0)"
        ),
    )
}

/// Shares measured in pictures that FigCraft 0.21 exported.
#[test]
fn a_shadow_falls_into_a_box_as_figcraft_draws_it() {
    let shader = runnable(INNER_SHADOW);
    #[rustfmt::skip]
    let cases = [
        // A blur of 16 on all sides.
        ([30.0; 4], [0.0, 0.0, 8.0, 0.0], vec![
            ([0.5, -59.5], 0.475), ([0.5, -55.5], 0.290), ([0.5, -50.5], 0.118), ([0.5, -43.5], 0.012),
            ([-99.5, 0.5], 0.475), ([-91.5, 0.5], 0.145), ([0.5, 53.5], 0.208), ([-87.5, -47.5], 0.302),
            ([-79.5, -39.5], 0.016), ([88.5, 47.5], 0.333), ([84.5, 43.5], 0.125), ([-74.5, -49.5], 0.125),
            ([-39.5, -29.5], 0.0), ([0.5, 0.5], 0.0),
        ]),
        // From the top, sharp.
        ([30.0; 4], [0.0, 12.0, 0.0, 0.0], vec![
            ([0.5, -59.5], 1.0), ([0.5, -48.5], 1.0), ([0.5, -47.5], 0.0), ([-83.5, -45.5], 1.0),
            ([-80.5, -45.5], 0.0), ([-99.5, 0.5], 0.0), ([0.5, 59.5], 0.0),
        ]),
        // From the top, sharp, and smaller than the box: the arcs of the hole are larger ones.
        ([30.0; 4], [0.0, 25.0, 0.0, -10.0], vec![
            ([0.5, -45.5], 1.0), ([0.5, -44.5], 0.0), ([-92.5, -39.5], 1.0), ([-88.5, -39.5], 0.0),
            ([-99.5, 0.5], 0.0),
        ]),
        // Past the arcs: the hole has none.
        ([30.0; 4], [0.0, 0.0, 0.0, 40.0], vec![
            ([-60.5, -19.5], 1.0), ([-59.5, -20.5], 1.0), ([-59.5, -19.5], 0.0), ([59.5, 19.5], 0.0),
        ]),
        // A blur of 100, wider than the box.
        ([30.0; 4], [0.0, 0.0, 50.0, 0.0], vec![
            ([0.5, 0.5], 0.267), ([0.5, -59.5], 0.518), ([-99.5, 0.5], 0.620), ([-39.5, -29.5], 0.396),
            ([-87.5, -47.5], 0.659),
        ]),
    ];
    for (radii, way, points) in cases {
        for (point, share) in points {
            let is = shade(&shader, radii, way, point);
            assert!(
                (is - share).abs() < 0.015,
                "{way:?} at {point:?}: {is}, not {share}"
            );
        }
    }
}

/// Away from the arcs a formula takes the place of the sum. Its edge may not show.
#[test]
fn the_shade_goes_on_where_the_sum_ends() {
    let shader = runnable(INNER_SHADOW);
    let (radii, way) = ([30.0, 12.0, 0.0, 30.0], [0.0, 0.0, 8.0, 0.0]);
    let edge = 100.0 - 30.0 - 3.0 * 8.0;
    for y in [-59.5, -52.5, -40.5, 0.5, 55.5] {
        let [near, far] = [0.01, -0.01].map(|x| shade(&shader, radii, way, [edge + x, y]));
        assert!((near - far).abs() < 0.004, "at {y}: {near}, {far}");
    }
}

/// Bevy blends in linear light what the shader gives it, and shows what FigCraft mixes.
#[test]
fn a_shade_on_a_known_ground_has_the_colour_of_the_design() {
    let shader = runnable(INNER_SHADOW);
    let clay = [0.91, 0.45, 0.29];
    let cream = [0.99, 0.95, 0.86];
    for (ink, alpha, ground) in [
        ([0.45, 0.12, 0.08], 0.35, clay),
        ([1.0, 0.93, 0.8], 0.6, clay),
        ([0.55, 0.36, 0.2], 0.25, cream),
        ([1.0, 1.0, 1.0], 0.9, cream),
        ([0.0, 0.0, 0.0], 1.0, cream),
        ([0.0, 0.0, 1.0], 0.5, [1.0, 1.0, 0.0]),
        ([1.0, 1.0, 1.0], 0.02, [0.0, 0.0, 0.0]),
    ] {
        let [r, g, b] = ink.map(|c: f32| c * alpha);
        let [x, y, z] = ground;
        let call = format!(
            "over(vec4<f32>({r:?}, {g:?}, {b:?}, {alpha:?}), vec3<f32>({x:?}, {y:?}, {z:?}))"
        );
        let blend = number(&shader, &format!("{call}.w"));
        for (i, channel) in ["x", "y", "z"].into_iter().enumerate() {
            let light = number(&shader, &format!("{call}.{channel}"));
            let shown = linear_to_srgb(light * blend + srgb_to_linear(ground[i]) * (1.0 - blend));
            let wanted = ground[i] + (ink[i] - ground[i]) * alpha;
            assert!(
                (shown - wanted).abs() < 0.002,
                "{ink:?} at {alpha} on {ground:?}, {channel}: {shown}, not {wanted}"
            );
        }
    }
}
