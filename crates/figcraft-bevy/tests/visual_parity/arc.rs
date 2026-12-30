//! Arcs and rings.

use std::env;
use std::f32::consts::TAU;

use bevy::ecs::system::RunSystemOnce;
use bevy::prelude::*;
use figcraft_bevy::schema::{ArcSpec, CornerRadii, FillSpec, UiNode, UiTree};
use figcraft_bevy::{UiArc, UiTreeAsset, spawn_ui_tree};

use super::common::{RED, component, frame};
use super::offscreen::Offscreen;
use super::{GROUND, draw, draw_at, filled};

const RED_PIXEL: [u8; 4] = [255, 0, 0, 255];
const SIZE: f32 = 100.0;
const RING: f32 = 0.75;

/// `share` of a turn from 12 o'clock.
fn arc(rect: [f32; 4], share: f32, inner_radius: f32) -> UiNode {
    let mut arc = ArcSpec {
        inner_radius,
        ..default()
    };
    arc.set_turns(0.0, share);
    let mut node = frame("Arc", rect);
    node.fills = vec![FillSpec::Arc {
        arc,
        srgb: RED,
        linear_veil_ink: false,
    }];
    node
}

fn alone(share: f32, inner_radius: f32) -> UiTree {
    let mut card = frame("Card", [0.0, 0.0, SIZE, SIZE]);
    card.children = vec![arc([0.0, 0.0, SIZE, SIZE], share, inner_radius)];
    component(card)
}

/// The pixel `radius` away from the middle, after `turn` from 12 o'clock.
fn on_clock(turn: f32, radius: f32) -> [u32; 2] {
    let (sin, cos) = (turn * TAU).sin_cos();
    [sin, -cos].map(|way| (0.5 * SIZE + radius * way) as u32)
}

fn assert_shows(pixel: impl Fn(u32, u32) -> [u8; 4], share: f32, inner_radius: f32) {
    for step in 0..16 {
        let turn = (step as f32 + 0.5) / 16.0;
        let is_shown = turn <= share;
        let wanted = if is_shown { RED_PIXEL } else { GROUND };
        let [x, y] = on_clock(turn, 0.88 * 0.5 * SIZE);
        assert_eq!(pixel(x, y), wanted, "{turn} of {share} on the rim");
        let is_filled = is_shown && inner_radius == 0.0;
        let wanted = if is_filled { RED_PIXEL } else { GROUND };
        let [x, y] = on_clock(turn, 0.5 * 0.5 * SIZE);
        assert_eq!(pixel(x, y), wanted, "{turn} of {share} half way in");
        let [x, y] = on_clock(turn, 1.08 * 0.5 * SIZE);
        if x.max(y) < SIZE as u32 {
            assert_eq!(pixel(x, y), GROUND, "{turn} of {share} beyond the rim");
        }
    }
}

#[test]
fn an_arc_shows_its_share_of_the_turn() {
    for inner_radius in [0.0, RING] {
        for share in [0.0, 0.25, 0.5, 0.75, 1.0] {
            let pixel = draw(alone(share, inner_radius), 1.0, Vec::new());
            assert_shows(pixel, share, inner_radius);
        }
    }
}

#[test]
fn a_whole_turn_has_no_seam() {
    let disc = draw(alone(1.0, 0.0), 1.0, Vec::new());
    let ring = draw(alone(1.0, RING), 1.0, Vec::new());
    for x in [49, 50] {
        for y in 1..50 {
            assert_eq!(disc(x, y), RED_PIXEL, "the disc at {x}, {y}");
        }
        for y in 1..12 {
            assert_eq!(ring(x, y), RED_PIXEL, "the ring at {x}, {y}");
        }
    }
}

#[test]
fn a_game_turns_an_arc_that_is_shown() {
    let size = Vec2::splat(SIZE);
    let blue = Color::srgb(0.0, 0.0, 1.0);
    let mut stage = Offscreen::new(&env::temp_dir(), size.as_uvec2(), size, blue);
    let world = stage.world();
    let asset = UiTreeAsset {
        tree: alone(0.25, RING),
        images: default(),
        sets: default(),
    };
    let ui = spawn_ui_tree(&mut world.commands(), &asset);
    world.flush();
    for share in [0.25, 0.75, 1.0, 0.0, f32::NAN] {
        let ui = ui.clone();
        let turn = move |mut arcs: Query<&mut UiArc>| {
            ui.set_bound_arc_turns("Arc", [0.0, share], &mut arcs)
        };
        let is_found = stage.world().run_system_once(turn).expect("a system");
        assert!(is_found);
        let picture = stage.capture().expect("a picture");
        let pixel = |x, y| {
            let pixel = picture.get_color_at(x, y).expect("a pixel in the picture");
            pixel.to_srgba().to_u8_array()
        };
        assert_shows(pixel, share, RING);
    }
}

#[test]
fn a_round_box_cuts_an_arc_and_a_fade_reaches_it() {
    let mut window = frame("Window", [0.0, 0.0, SIZE, SIZE]);
    window.clip_children = true;
    window.radii = CornerRadii::all(0.5 * SIZE);
    window.children = vec![arc([-50.0, -50.0, 200.0, 200.0], 1.0, 0.0)];
    let mut card = frame("Card", [0.0, 0.0, SIZE, SIZE]);
    card.children = vec![window];
    let pixel = draw(component(card), 1.0, Vec::new());
    for [x, y] in [[8, 8], [91, 8], [8, 91], [91, 91]] {
        assert_eq!(pixel(x, y), GROUND, "the corner at {x}, {y}");
    }
    assert_eq!(pixel(20, 20), RED_PIXEL);
    assert_eq!(pixel(1, 50), RED_PIXEL);

    let faded = draw_at(alone(1.0, 0.0), 1.0, Vec::new(), 0.5)(30, 30);
    let mut card = frame("Card", [0.0, 0.0, SIZE, SIZE]);
    card.children = vec![filled("Box", [0.0, 0.0, SIZE, SIZE], RED)];
    let wanted = draw_at(component(card), 1.0, Vec::new(), 0.5)(30, 30);
    assert_eq!(faded, wanted);
    assert_ne!(faded, RED_PIXEL);
}
