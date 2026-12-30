//! Strokes of one colour and in a gradient.

use figcraft_bevy_schema::*;
use serde_json::json;

const INK: [f32; 4] = [0.0, 0.25, 0.5, 1.0];

fn in_gradient(align: StrokeAlign, alphas: &[f32]) -> StrokeSpec {
    let stops = alphas.iter().map(|alpha| GradientStop {
        position: 0.5,
        srgb: [0.0, 0.25, 0.5, *alpha],
    });
    StrokeSpec {
        weight: 4.0,
        align,
        paint: StrokePaint::LinearGradient {
            from: [0.5, 0.0],
            to: [0.5, 1.0],
            stops: stops.collect(),
        },
    }
}

/// Exports from before strokes had gradients stay readable, and the same comes out again.
#[test]
fn a_stroke_of_one_colour_is_written_as_before() {
    let old = json!({"weight": 4.0, "align": "inside", "srgb": [0.0, 0.25, 0.5, 1.0]});
    let stroke: StrokeSpec = serde_json::from_value(old.clone()).expect("a stroke");
    assert_eq!(stroke, StrokeSpec::solid(4.0, StrokeAlign::Inside, INK));
    assert!(!stroke.is_gradient());
    assert_eq!(serde_json::to_value(&stroke).expect("JSON"), old);
}

#[test]
fn a_stroke_in_a_gradient_goes_through_json() {
    let stroke = in_gradient(StrokeAlign::Outside, &[1.0, 0.0]);
    assert!(stroke.is_gradient());
    let written = serde_json::to_value(&stroke).expect("JSON");
    let wanted = json!({
        "weight": 4.0, "align": "outside", "from": [0.5, 0.0], "to": [0.5, 1.0],
        "stops": [
            {"position": 0.5, "srgb": [0.0, 0.25, 0.5, 1.0]},
            {"position": 0.5, "srgb": [0.0, 0.25, 0.5, 0.0]},
        ],
    });
    assert_eq!(written, wanted);
    let read: StrokeSpec = serde_json::from_value(written).expect("a stroke");
    assert_eq!(read, stroke);
}

#[test]
fn a_stroke_without_a_paint_is_an_error() {
    let bare = json!({"weight": 4.0, "align": "inside"});
    assert!(serde_json::from_value::<StrokeSpec>(bare).is_err());
}

#[test]
fn a_stroke_reaches_out_of_its_box_by_its_align() {
    for (align, outset) in [
        (StrokeAlign::Inside, 0.0),
        (StrokeAlign::Center, 2.0),
        (StrokeAlign::Outside, 4.0),
    ] {
        assert_eq!(StrokeSpec::solid(4.0, align, INK).outset(), outset);
        assert_eq!(in_gradient(align, &[1.0]).outset(), outset);
    }
}

#[test]
fn a_stroke_hides_what_is_under_it_where_every_stop_does() {
    let inside = |alphas: &[f32]| in_gradient(StrokeAlign::Inside, alphas);
    assert!(inside(&[1.0, 1.0]).is_opaque(1.0));
    assert!(!inside(&[1.0, 0.9, 1.0]).is_opaque(1.0));
    assert!(!inside(&[1.0, 1.0]).is_opaque(0.5), "it fades");
    assert!(!inside(&[]).is_opaque(1.0), "it shows nothing");
    assert!(StrokeSpec::solid(4.0, StrokeAlign::Inside, INK).is_opaque(1.0));
    assert!(!StrokeSpec::solid(4.0, StrokeAlign::Inside, INK).is_opaque(0.5));
}
