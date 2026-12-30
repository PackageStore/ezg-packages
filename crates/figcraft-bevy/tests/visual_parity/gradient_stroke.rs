//! Strokes in a linear gradient.

use bevy::prelude::*;
use figcraft_bevy::schema::*;

use super::common::{component, frame, solid};
use super::stroke::depth;
use super::{GREEN, GROUND, PLUM, draw, draw_at, filled};

const RED_PIXEL: [u8; 4] = [255, 0, 0, 255];
/// An odd share of its height is the middle of a row.
const CARD: [f32; 4] = [20.0, 20.0, 100.0, 110.0];
const SIDES: [u32; 2] = [140, 150];
const WEIGHT: f32 = 8.0;
const DOWN: [[f32; 2]; 2] = [[0.5, 0.0], [0.5, 1.0]];
const ALIGNS: [StrokeAlign; 3] = [
    StrokeAlign::Inside,
    StrokeAlign::Center,
    StrokeAlign::Outside,
];

fn stop(position: f32, srgb: [f32; 4]) -> GradientStop {
    GradientStop { position, srgb }
}

/// Three stops of one red, which should show as if there were none.
fn plain(alpha: f32) -> Vec<GradientStop> {
    let red = [1.0, 0.0, 0.0, alpha];
    [0.0, 0.45, 1.0].map(|at| stop(at, red)).into()
}

/// An empty box with a stroke.
fn rim(align: StrokeAlign, [from, to]: [[f32; 2]; 2], stops: Vec<GradientStop>) -> UiNode {
    let mut rim = frame("Rim", CARD);
    rim.stroke = Some(StrokeSpec {
        weight: WEIGHT,
        align,
        paint: StrokePaint::LinearGradient { from, to, stops },
    });
    rim
}

fn on_sheet(node: UiNode) -> UiTree {
    let [width, height] = SIDES.map(|side| side as f32);
    let mut sheet = frame("Sheet", [0.0, 0.0, width, height]);
    sheet.children = vec![node];
    component(sheet)
}

fn pixels([width, height]: [u32; 2]) -> impl Iterator<Item = [u32; 2]> {
    (0..height).flat_map(move |y| (0..width).map(move |x| [x, y]))
}

fn assert_near(is: [u8; 4], wanted: [f32; 3], most: f32, at: &str) {
    for (is, wanted) in is.into_iter().zip(wanted.map(|it| 255.0 * it)) {
        let miss = (f32::from(is) - wanted).abs();
        assert!(miss <= most, "{at}: {is}, not {wanted}");
    }
}

/// FigCraft takes the box of the layer for every align, and the last colour past its ends.
#[test]
fn a_gradient_runs_over_the_box_and_not_over_the_stroke() {
    let stops = vec![
        stop(0.0, [0.0, 0.0, 0.0, 1.0]),
        stop(1.0, [1.0, 1.0, 1.0, 1.0]),
    ];
    let [left, top, width, height] = CARD;
    for run in [DOWN, [[0.0, 0.0], [1.0, 1.0]], [[1.0, 0.25], [0.0, 0.5]]] {
        let [from, to] = run.map(Vec2::from);
        for (align, outset) in ALIGNS.into_iter().zip([0.0, 4.0, 8.0]) {
            let pixel = draw(on_sheet(rim(align, run, stops.clone())), 1.0, Vec::new());
            for [x, y] in pixels(SIDES) {
                let is_in = |reach: f32| {
                    let rect = [
                        left - reach,
                        top - reach,
                        width + 2.0 * reach,
                        height + 2.0 * reach,
                    ];
                    depth([x, y], rect, 0.0) > 0.0
                };
                let name = format!("{align:?} along {run:?} at {x}, {y}");
                if !is_in(outset) || is_in(outset - WEIGHT) {
                    assert_eq!(pixel(x, y), GROUND, "{name}");
                    continue;
                }
                let at = UVec2::new(x, y).as_vec2() + 0.5 - Vec2::new(left, top);
                let way = to - from;
                let share = (at / Vec2::new(width, height) - from).dot(way) / way.length_squared();
                assert_near(pixel(x, y), [share.clamp(0.0, 1.0); 3], 1.0, &name);
            }
        }
    }
}

/// The light on the upper rim of a button: nothing of it may veil the face that it lies on.
#[test]
fn an_empty_rim_that_fades_out_is_hollow() {
    const LIGHT: [f32; 3] = [1.0, 243.0 / 255.0, 168.0 / 255.0];
    const FACE: [u8; 4] = [42, 33, 64, 255];
    let [r, g, b] = LIGHT;
    let light = |position, alpha| stop(position, [r, g, b, alpha]);
    let stops = vec![light(0.0, 1.0), light(0.3, 0.45), light(0.65, 0.0)];
    let weight = 4.0;
    for (rect, radius) in [
        ([10.0, 10.0, 120.0, 80.0], 24.0),
        ([10.0, 10.0, 120.0, 80.0], 40.0),
        ([20.0, 20.0, 100.0, 100.0], 50.0),
    ] {
        let mut rim = rim(StrokeAlign::Inside, DOWN, stops.clone());
        rim.layout = frame("Rim", rect).layout;
        rim.radii = CornerRadii::all(radius);
        rim.stroke.as_mut().expect("a stroke").weight = weight;
        let mut tree = on_sheet(rim);
        tree.root.fills = vec![solid(PLUM)];
        let pixel = draw(tree, 1.0, Vec::new());
        let mut lit = 0;
        for [x, y] in pixels(SIDES) {
            let depth = depth([x, y], rect, radius);
            let share = (y as f32 + 0.5 - rect[1]) / rect[3];
            let name = format!("{rect:?} at {x}, {y}");
            if !(-1.0..=weight + 1.0).contains(&depth) || share >= 0.65 {
                assert_eq!(pixel(x, y), FACE, "{name}");
            } else if (1.0..=weight - 1.0).contains(&depth) {
                let alpha = if share < 0.3 {
                    1.0 - 0.55 * share / 0.3
                } else {
                    0.45 * (0.65 - share) / 0.35
                };
                let mix = [0, 1, 2].map(|i| PLUM[i] + (LIGHT[i] - PLUM[i]) * alpha);
                assert_near(pixel(x, y), mix, 12.0, &name);
                lit += 1;
            }
        }
        assert!(lit > 100, "{lit} pixels of light");
    }
}

/// Bevy's own gradient draws the row that the middle stop lies in twice.
#[test]
fn a_faded_stroke_shows_none_of_its_stops() {
    let tree = on_sheet(rim(StrokeAlign::Inside, DOWN, plain(0.5)));
    let pixel = draw(tree, 1.0, Vec::new());
    let shown = pixel(24, 24);
    assert!(
        shown[0] > 100 && shown[2] > 100,
        "{shown:?} is half of each"
    );
    for y in 21..129 {
        for x in [21, 24, 27, 112, 118] {
            assert_eq!(pixel(x, y), shown, "{x}, {y}");
        }
    }
}

#[test]
fn a_stroke_fades_with_its_box_and_with_its_tree() {
    let faded = |alpha: f32, own: f32, of_tree: f32| {
        let mut rim = rim(StrokeAlign::Center, DOWN, plain(alpha));
        rim.opacity = own;
        rim.radii = CornerRadii::all(30.0);
        draw_at(on_sheet(rim), 1.0, Vec::new(), of_tree)
    };
    let wanted = faded(0.5, 1.0, 1.0);
    let (own, of_tree) = (faded(1.0, 0.5, 1.0), faded(1.0, 1.0, 0.5));
    for [x, y] in pixels(SIDES) {
        assert_eq!(own(x, y), wanted(x, y), "the box at {x}, {y}");
        assert_eq!(of_tree(x, y), wanted(x, y), "the tree at {x}, {y}");
    }
}

/// A box cuts what is in it and not its own stroke, which only a box above cuts.
#[test]
fn a_box_that_clips_keeps_the_stroke_around_it() {
    let mut card = rim(StrokeAlign::Outside, DOWN, plain(1.0));
    card.layout = frame("Rim", [20.0, 4.0, 100.0, 110.0]).layout;
    card.clip_children = true;
    card.children = vec![filled("Leaf", [50.0, 50.0, 100.0, 100.0], GREEN)];
    let mut window = frame("Window", [0.0, 16.0, 140.0, 134.0]);
    window.clip_children = true;
    window.children = vec![card];
    let pixel = draw(on_sheet(window), 1.0, Vec::new());
    for (at, wanted) in [
        ([12, 75], RED_PIXEL),
        ([127, 137], RED_PIXEL),
        ([128, 100], GROUND),
        ([119, 129], [0, 255, 0, 255]),
        ([60, 60], GROUND),
        ([60, 16], RED_PIXEL),
        ([60, 15], GROUND),
    ] {
        assert_eq!(pixel(at[0], at[1]), wanted, "{at:?}");
    }
}

#[test]
fn a_round_box_cuts_the_strokes_in_it() {
    let mut window = frame("Window", CARD);
    window.radii = CornerRadii::all(50.0);
    window.clip_children = true;
    let mut rim = rim(StrokeAlign::Inside, DOWN, plain(1.0));
    rim.layout = frame("Rim", [0.0, 0.0, CARD[2], CARD[3]]).layout;
    window.children = vec![rim];
    let pixel = draw(on_sheet(window), 1.0, Vec::new());
    for [x, y] in pixels(SIDES) {
        let [in_window, in_rim] = [50.0, 0.0].map(|radius| depth([x, y], CARD, radius));
        if in_window < -1.0 || in_rim > WEIGHT {
            assert_eq!(pixel(x, y), GROUND, "{x}, {y}");
        } else if in_window > 1.0 {
            assert_eq!(pixel(x, y), RED_PIXEL, "{x}, {y}");
        }
    }
    assert_eq!(pixel(70, 21), RED_PIXEL, "up to the edge of the box");
}
