//! Texts that the design file fades.

mod common;

use bevy::prelude::*;
use common::*;
use figcraft_bevy::schema::*;
use figcraft_bevy::{UiOpacity, UiText};

const CREAM: [f32; 4] = [1.0, 0.964_705_9, 0.878_431_4, 1.0];
const PLUM: [f32; 4] = [0.164_705_89, 0.129_411_77, 0.250_980_4, 1.0];

/// The box of a label of `opacity`.
fn spawn_label(color: [f32; 4], opacity: f32, change: fn(&mut TextSpec)) -> (App, Entity) {
    let mut label = text("Label", "Go");
    label.opacity = opacity;
    let spec = label.text.as_mut().expect("a text");
    spec.color_srgb = color;
    change(spec);
    let mut app = app(1080, 2400);
    let ui = spawn(&mut app, component(label));
    (app, ui.root)
}

fn colors(app: &App, label: Entity) -> Vec<Color> {
    let block = get::<Children>(app, label)[0];
    let lines = get::<Children>(app, block).iter();
    lines.map(|line| get::<TextColor>(app, line).0).collect()
}

fn face(color: [f32; 4], opacity: f32) -> Color {
    let (app, label) = spawn_label(color, opacity, |_| {});
    colors(&app, label)[0]
}

fn color([r, g, b, a]: [f32; 4]) -> Color {
    Color::srgba(r, g, b, a)
}

/// What Bevy shows of `ink` over `ground`, and FigCraft of the ink at `opacity`.
fn mixed(ink: Color, opacity: f32, ground: [u8; 3]) -> [[f32; 3]; 2] {
    let Srgba {
        red,
        green,
        blue,
        alpha,
    } = ink.to_srgba();
    let ground = ground.map(|c| f32::from(c) / 255.0);
    let pairs = [(red, ground[0]), (green, ground[1]), (blue, ground[2])];
    let linear = |(ink, under): (f32, f32)| {
        let mixed = srgb_to_linear(ink) * alpha + srgb_to_linear(under) * (1.0 - alpha);
        255.0 * linear_to_srgb(mixed)
    };
    let encoded = |(ink, under): (f32, f32)| 255.0 * (ink * opacity + under * (1.0 - opacity));
    [pairs.map(linear), pairs.map(encoded)]
}

fn worst([shown, design]: [[f32; 3]; 2]) -> f32 {
    let pairs = shown.into_iter().zip(design);
    pairs.map(|(a, b)| (a - b).abs()).fold(0.0, f32::max)
}

#[test]
fn an_opaque_text_and_a_clear_one_keep_their_colour() {
    for ink in [CREAM, PLUM, RED] {
        assert_eq!(face(ink, 1.0), color(ink));
        assert_eq!(face(ink, 0.0), color(ink).with_alpha(0.0));
    }
}

#[test]
fn a_faded_text_is_as_dense_as_in_the_design_file() {
    let grounds = [
        ("light on dark", CREAM, 0.6, [44, 34, 62], 5.5),
        ("dark on light", PLUM, 0.6, [179, 213, 142], 8.5),
        ("dark on a strong colour", PLUM, 0.5, [140, 203, 79], 8.5),
    ];
    for (name, ink, opacity, ground, most) in grounds {
        let is = worst(mixed(face(ink, opacity), opacity, ground));
        assert!(is < most, "{name}: {is}");
        let plain = worst(mixed(color(ink).with_alpha(opacity), opacity, ground));
        assert!(plain > 3.0 * is, "{name}: {is}, {plain} as it was");
    }
}

#[test]
fn the_alpha_of_the_paint_counts_as_that_of_the_layer() {
    let [r, g, b, _] = CREAM;
    assert_eq!(face([r, g, b, 0.6], 1.0), face(CREAM, 0.6));
}

#[test]
fn a_faded_text_with_an_outline_or_a_shadow_fades_as_one_picture() {
    let outline = |text: &mut TextSpec| {
        text.outline = Some(TextOutlineSpec {
            width_px: 6.0,
            color_srgb: PLUM,
        });
    };
    let shadow = |text: &mut TextSpec| {
        text.style.shadow = Some(TextShadowSpec {
            offset: [0.0, 4.0],
            blur: 0.0,
            color_srgb: PLUM,
        });
    };
    let changes: [fn(&mut TextSpec); 2] = [outline, shadow];
    for change in changes {
        let (app, label) = spawn_label(CREAM, 0.6, change);
        let colors = colors(&app, label);
        let (face, copies) = colors.split_last().expect("lines");
        assert_eq!(*face, color(CREAM), "opaque in the picture");
        assert!(copies.iter().all(|it| *it == color(PLUM)), "{copies:?}");
    }
}

#[test]
fn a_faded_text_fades_on_with_its_tree() {
    let (mut app, label) = spawn_label(CREAM, 0.6, |_| {});
    let alpha = |app: &App| {
        let face = get::<UiText>(app, label).face().expect("a face");
        get::<TextColor>(app, face).0.alpha()
    };
    let whole = alpha(&app);
    for (opacity, wanted) in [(0.5, 0.5 * whole), (0.0, 0.0), (1.0, whole)] {
        app.world_mut().entity_mut(label).insert(UiOpacity(opacity));
        app.update();
        assert_eq!(alpha(&app), wanted, "{opacity}");
    }
}
