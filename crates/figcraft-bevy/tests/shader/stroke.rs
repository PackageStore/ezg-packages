//! Strokes in a gradient as FigCraft draws them.

use super::{number, runnable};

pub const STROKE: &str = concat!(
    include_str!("../../src/rounded_box.wgsl"),
    include_str!("../../src/gradient.wgsl"),
    include_str!("../../src/stroke.wgsl")
);

/// Shares of a stroke of 8 on a box of 100 × 60, measured in pictures that FigCraft 0.21 exported.
/// The points are relative to the middle of the box.
#[test]
fn a_stroke_covers_what_figcraft_covers() {
    let shader = runnable(STROKE);
    #[rustfmt::skip]
    let points = [
        // At the top, from the outside in.
        ([0.5, -37.5], [0.0, 0.0, 1.0]), ([0.5, -33.5], [0.0, 1.0, 1.0]), ([0.5, -29.5], [1.0, 1.0, 0.0]),
        ([0.5, -25.5], [1.0, 0.0, 0.0]), ([0.5, -21.5], [0.0, 0.0, 0.0]),
        // The corners with a radius of 40, 10, 0 and 15.
        ([-41.5, -21.5], [0.0, 0.0, 1.0]), ([-39.5, -19.5], [0.0, 1.0, 1.0]), ([-35.5, -15.5], [1.0, 0.627, 0.0]),
        ([51.5, -30.5], [0.0, 0.0, 1.0]), ([47.5, -26.5], [0.565, 1.0, 0.439]), ([45.5, -24.5], [1.0, 1.0, 0.0]),
        ([57.5, 37.5], [0.0, 0.0, 1.0]), ([53.5, 33.5], [0.0, 1.0, 1.0]), ([49.5, 29.5], [1.0, 1.0, 0.0]),
        ([45.5, 25.5], [1.0, 0.0, 0.0]),
        ([-45.5, 26.5], [0.0, 1.0, 1.0]), ([-43.5, 24.5], [1.0, 1.0, 0.0]), ([-41.5, 22.5], [1.0, 0.0, 0.0]),
        ([0.5, 0.5], [0.0, 0.0, 0.0]),
    ];
    for ([x, y], shares) in points {
        for ((outset, inset), share) in [(0.0, 8.0), (4.0, 4.0), (8.0, 0.0)].into_iter().zip(shares)
        {
            let call = format!(
                "in_ring(vec2<f32>({x:?}, {y:?}), vec2<f32>(100.0, 60.0), \
                 vec4<f32>(40.0, 10.0, 0.0, 15.0), {outset:?}, {inset:?})"
            );
            let is = number(&shader, &call);
            assert!(
                (is - share).abs() < 0.13,
                "{outset} out at {x}, {y}: {is}, not {share}"
            );
        }
    }
}
