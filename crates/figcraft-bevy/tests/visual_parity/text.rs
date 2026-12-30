//! Texts that the design file fades with their outline.

use figcraft_bevy::schema::{TextOutlineSpec, UiNode};

use super::common::{component, text};
use super::{PLUM, draw, filled};

const CREAM: [f32; 4] = [1.0, 0.964_705_9, 0.878_431_4, 1.0];
const PLATE: [f32; 4] = [44.0 / 255.0, 34.0 / 255.0, 62.0 / 255.0, 1.0];
const MOSS: [f32; 4] = [60.0 / 255.0, 90.0 / 255.0, 60.0 / 255.0, 1.0];

/// A bar with a wide outline, larger than its box.
fn label(opacity: f32) -> UiNode {
    let mut label = text("Label", "I");
    label.layout = filled("", [0.0, 0.0, 200.0, 160.0], PLATE).layout;
    label.opacity = opacity;
    let spec = label.text.as_mut().expect("a text");
    spec.style.font_size = 160.0;
    spec.color_srgb = CREAM;
    spec.outline = Some(TextOutlineSpec {
        width_px: 12.0,
        color_srgb: PLUM,
    });
    label
}

/// A pixel in the face and one in the outline, on a card of the colour `plate`.
fn face_and_outline(plate: [f32; 4], opacity: f32) -> [[u8; 4]; 2] {
    let mut card = filled("Card", [0.0, 0.0, 200.0, 160.0], plate);
    card.children = vec![label(opacity)];
    let pixel = draw(component(card), 1.0, Vec::new());
    [pixel(75, 30), pixel(61, 30)]
}

fn is_near(is: [u8; 4], wanted: [u8; 4], most: u8) -> bool {
    is.iter().zip(wanted).all(|(a, b)| a.abs_diff(b) <= most)
}

#[test]
fn a_faded_label_looks_as_in_figcraft() {
    let [face, _] = face_and_outline(PLATE, 0.6);
    // Measured in a picture that FigCraft exported.
    assert!(is_near(face, [172, 162, 159, 255], 6), "{face:?}");
}

#[test]
fn the_outline_does_not_show_through_the_face() {
    let [face, outline] = face_and_outline(MOSS, 0.6);
    assert!(is_near(face, [177, 184, 158, 255], 8), "{face:?}");
    assert!(is_near(outline, [49, 56, 62, 255], 8), "{outline:?}");
}

#[test]
fn an_opaque_label_keeps_its_colours() {
    let [face, outline] = face_and_outline(PLATE, 1.0);
    assert_eq!(face, [255, 246, 224, 255]);
    assert_eq!(outline, [42, 33, 64, 255]);
}
