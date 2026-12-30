//! Arcs as FigCraft draws them.

use std::f32::consts::{FRAC_PI_2, PI, TAU};

use wesl::syntax::TranslationUnit;

use super::{number, runnable};

pub const ARC: &str = concat!(
    include_str!("../../src/rounded_box.wgsl"),
    include_str!("../../src/arc.wgsl")
);

struct Arc {
    size: [f32; 2],
    start: f32,
    sweep: f32,
    inner: f32,
}

/// A point from the middle, and how much of a pixel there is covered.
type Share = ([f32; 2], f32);

/// `in_arc` of the shader at `[x, y]` from the middle.
fn share(shader: &TranslationUnit, arc: &Arc, [x, y]: [f32; 2]) -> f32 {
    let [width, height] = arc.size;
    let reach = 0.5 * arc.sweep;
    let (middle, inner) = (arc.start + reach, arc.inner);
    let call = format!(
        "in_arc(vec2<f32>({x:?}, {y:?}), vec2<f32>({width:?}, {height:?}), \
         vec4<f32>({middle:?}, {reach:?}, {inner:?}, 0.0))"
    );
    number(shader, &call)
}

/// Shares measured in pictures that FigCraft 0.21 exported.
#[test]
fn an_arc_covers_what_figcraft_covers() {
    let ring = |size: f32, sweep, inner| Arc {
        size: [size; 2],
        start: -FRAC_PI_2,
        sweep,
        inner,
    };
    let oval = Arc {
        size: [437.1, 334.9],
        start: -1.5359,
        sweep: 2.0246,
        inner: 0.947,
    };
    let half = Arc {
        start: 0.0,
        ..ring(80.0, PI, 0.5)
    };
    #[rustfmt::skip]
    let cases: [(&str, Arc, &[Share]); 7] = [
        ("more than half of a disc", ring(86.0, 3.665_191_4, 0.0), &[
            ([17.5, -22.5], 1.0), ([0.5, -40.5], 1.0), ([0.5, 0.5], 1.0), ([-0.5, -22.5], 0.0),
            ([-22.5, 0.5], 0.0), ([-17.5, 25.5], 0.0), ([-12.5, 22.5], 0.937),
        ]),
        ("two thirds of a ring", ring(99.0, 4.0 * PI / 3.0, 0.84), &[
            ([0.0, -46.0], 0.502), ([-1.0, -46.0], 0.0), ([0.0, -41.0], 0.0), ([45.0, 0.0], 1.0),
            ([41.0, 0.0], 0.0), ([-44.0, 0.0], 0.0), ([-40.0, 27.0], 1.0), ([0.0, 0.0], 0.0),
        ]),
        ("a whole ring", ring(126.0, TAU, 0.81), &[
            ([-0.5, -57.5], 1.0), ([0.5, -57.5], 1.0), ([-0.5, -51.5], 1.0), ([-0.5, -50.5], 0.0),
            ([51.5, 0.5], 1.0), ([-32.5, -32.5], 0.0),
        ]),
        ("a part of an oval ring", oval, &[
            ([-0.05, -162.95], 0.0), ([10.95, -163.95], 1.0), ([81.95, -150.95], 1.0),
            ([208.95, -16.95], 1.0), ([211.95, -66.95], 0.0), ([181.95, 63.05], 0.0),
        ]),
        ("a narrow slice", ring(200.0, 0.01, 0.0), &[
            ([0.5, -96.5], 1.0), ([1.5, -96.5], 0.0), ([0.5, -59.5], 0.502), ([-0.5, -59.5], 0.0),
        ]),
        ("all but a narrow slice", ring(200.0, TAU - 0.01, 0.0), &[
            ([-0.5, -96.5], 0.0), ([0.5, -96.5], 1.0), ([-0.5, -59.5], 0.502), ([0.5, -59.5], 1.0),
        ]),
        ("half of a ring", half, &[
            ([35.5, -0.5], 0.0), ([35.5, 0.5], 1.0), ([-34.5, -0.5], 0.0), ([-34.5, 0.5], 1.0),
            ([0.5, 35.5], 1.0),
        ]),
    ];
    let shader = runnable(ARC);
    for (of, arc, shares) in &cases {
        for (point, wanted) in *shares {
            let is = share(&shader, arc, *point);
            assert!(
                (is - wanted).abs() < 0.13,
                "{of} at {point:?}: {is}, not {wanted}"
            );
        }
    }
}

#[test]
fn a_whole_turn_has_no_seam_and_none_shows_nothing() {
    let shader = runnable(ARC);
    let points = [
        [-0.2, -30.0],
        [0.2, -30.0],
        [0.0, -30.0],
        [0.0, 30.0],
        [0.0, 0.0],
    ];
    for start in [-FRAC_PI_2, 0.0, 2.0, 40.0] {
        for (sweep, wanted) in [(TAU, 1.0), (0.0, 0.0)] {
            let disc = Arc {
                size: [80.0, 80.0],
                start,
                sweep,
                inner: 0.0,
            };
            for point in points {
                let is = share(&shader, &disc, point);
                assert!(
                    (is - wanted).abs() < 1e-3,
                    "{sweep} from {start} at {point:?}: {is}"
                );
            }
        }
    }
}
