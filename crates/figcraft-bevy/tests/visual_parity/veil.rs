//! Veils over grounds from bright to dark.

use figcraft_bevy::schema::FillSpec;

use super::common::{component, frame};
use super::{draw, filled};

const SIDE: u32 = 20;
const NAVY: [u8; 3] = [43, 63, 110];

fn srgb([r, g, b]: [u8; 3]) -> [f32; 4] {
    let [r, g, b] = [r, g, b].map(|c| f32::from(c) / 255.0);
    [r, g, b, 1.0]
}

/// What Bevy shows of a veil of `opacity` over each of `grounds`.
fn veiled(grounds: &[[u8; 3]], opacity: f32) -> Vec<[u8; 3]> {
    let side = SIDE as f32;
    let whole = [0.0, 0.0, side * grounds.len() as f32, side];
    let mut veil = frame("Veil", whole);
    veil.opacity = opacity;
    veil.fills = vec![FillSpec::Solid {
        srgb: srgb(NAVY),
        linear_veil_ink: true,
    }];
    let mut card = frame("Card", whole);
    let places = grounds.iter().zip(0u8..);
    let plates = places.map(|(ground, at)| {
        let rect = [side * f32::from(at), 0.0, side, side];
        filled("Ground", rect, srgb(*ground))
    });
    card.children = plates.chain([veil]).collect();
    let pixel = draw(component(card), 1.0, Vec::new());
    let columns = (0..grounds.len() as u32).map(|at| pixel(SIDE * at + SIDE / 2, SIDE / 2));
    columns.map(|[r, g, b, _]| [r, g, b]).collect()
}

#[test]
fn a_veil_is_near_the_design_on_bright_and_dark_grounds() {
    let opacity = 0.55;
    let grounds = [
        ("a gold emblem", [255, 205, 10], 19),
        ("skin", [214, 150, 112], 10),
        ("a grey wall", [128, 128, 128], 10),
        ("a dark plate", [44, 34, 62], 5),
    ];
    let shown = veiled(&grounds.map(|(_, ground, _)| ground), opacity);
    for ((name, ground, most), shown) in grounds.into_iter().zip(shown) {
        for i in 0..3 {
            let [ink, under] = [NAVY[i], ground[i]].map(f32::from);
            let design = (ink * opacity + under * (1.0 - opacity)).round() as u8;
            let miss = design.abs_diff(shown[i]);
            assert!(miss <= most, "{name}, channel {i}: {shown:?}, not {design}");
        }
    }
}
