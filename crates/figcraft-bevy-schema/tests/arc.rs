//! Arcs.

use std::f32::consts::{FRAC_PI_2, PI, TAU};

use figcraft_bevy_schema::{ArcSpec, FillSpec};
use serde_json::{from_value, json, to_value};

#[test]
fn an_arc_is_written_as_the_design_has_it() {
    let arc = ArcSpec {
        start: 0.5,
        sweep: 2.0,
        inner_radius: 0.75,
    };
    let fill = FillSpec::Arc {
        arc,
        srgb: [1.0, 0.5, 0.0, 1.0],
        linear_veil_ink: false,
    };
    let written = to_value(&fill).expect("json");
    let wanted = json!({
        "type": "arc", "arc": {"start": 0.5, "sweep": 2.0, "inner_radius": 0.75}, "srgb": [1.0, 0.5, 0.0, 1.0],
    });
    assert_eq!(written, wanted);
    assert_eq!(from_value::<FillSpec>(written).expect("a fill"), fill);
}

#[test]
fn turns_go_clockwise_from_the_top_and_keep_the_hole() {
    for ([from, to], start, sweep) in [
        ([0.0, 0.0], -FRAC_PI_2, 0.0),
        ([0.0, 0.25], -FRAC_PI_2, FRAC_PI_2),
        ([0.25, 1.0], 0.0, 1.5 * PI),
        ([0.75, 1.25], PI, PI),
        ([0.0, 1.0], -FRAC_PI_2, TAU),
    ] {
        let mut arc = ArcSpec {
            inner_radius: 0.84,
            ..ArcSpec::default()
        };
        arc.set_turns(from, to);
        assert!((arc.start - start).abs() < 1e-6, "{from} to {to}: {arc:?}");
        assert!((arc.sweep - sweep).abs() < 1e-6, "{from} to {to}: {arc:?}");
        assert_eq!(arc.inner_radius, 0.84);
    }
}
