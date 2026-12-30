//! Corners longer than half of the short side.

use bevy::prelude::*;
use figcraft_bevy::schema::{BoxShadowSpec, UiNode};

use super::common::{RED, component, frame, image, solid};
use super::{GOLD, GROUND, draw, filled, gold};

const RED_PIXEL: [u8; 4] = [255, 0, 0, 255];
const BLACK_PIXEL: [u8; 4] = [0, 0, 0, 255];
const SIZE: [u32; 2] = [448, 316];
const RADIUS: f32 = 220.0;
/// Around the middle of the height, where half of the short side would end an arc or make a notch.
const ROWS: [u32; 10] = [20, 90, 150, 157, 158, 159, 180, 200, 230, 315];

fn arch(name: &str) -> UiNode {
    let mut arch = frame(name, [0.0, 0.0, SIZE[0] as f32, SIZE[1] as f32]);
    arch.radii = [RADIUS, RADIUS, 0.0, 0.0].into();
    arch
}

/// How far the arcs take the two ends of a row in.
fn lost(row: u32) -> u32 {
    let up = (RADIUS - row as f32 - 0.5).max(0.0);
    (RADIUS - (RADIUS * RADIUS - up * up).sqrt()) as u32
}

fn assert_is_arch(pixel: impl Fn(u32, u32) -> [u8; 4], left: [u8; 4], right: [u8; 4]) {
    for row in ROWS {
        let (lost, last) = (lost(row), SIZE[0] - 1);
        assert_eq!(pixel(lost + 3, row), left, "inside on the left of {row}");
        assert_eq!(pixel(last - lost - 3, row), right, "inside, right of {row}");
        if lost < 3 {
            continue;
        }
        assert_eq!(pixel(lost - 3, row), GROUND, "outside, left of {row}");
        let outside = last + 3 - lost;
        assert_eq!(pixel(outside, row), GROUND, "outside, right of {row}");
    }
}

#[test]
fn an_arch_cuts_what_is_in_it() {
    let mut coin = frame("Coin", [224.0, 0.0, 224.0, 316.0]);
    coin.fills = vec![image("gold.png", default())];
    let mut gate = arch("Gate");
    gate.clip_children = true;
    gate.children = vec![filled("Paint", [0.0, 0.0, 224.0, 316.0], RED), coin];
    let pixel = draw(component(gate), 1.0, vec![("gold.png", gold())]);
    assert_is_arch(pixel, RED_PIXEL, GOLD);
}

#[test]
fn an_arch_has_its_shape_alone_and_in_a_box_that_clips() {
    let mut door = arch("Door");
    door.fills = vec![solid(RED)];
    let alone = draw(component(door.clone()), 1.0, Vec::new());
    assert_is_arch(alone, RED_PIXEL, RED_PIXEL);

    let mut wall = frame("Wall", [0.0, 0.0, SIZE[0] as f32, SIZE[1] as f32]);
    wall.radii = [2.0; 4].into();
    wall.clip_children = true;
    wall.children = vec![door];
    let clipped = draw(component(wall), 1.0, Vec::new());
    assert_is_arch(clipped, RED_PIXEL, RED_PIXEL);
}

#[test]
fn an_arch_throws_a_shadow_of_its_shape() {
    let mut door = arch("Door");
    door.fills = vec![solid(RED)];
    door.shadows = vec![BoxShadowSpec {
        offset: [30.0, 0.0],
        blur: 0.0,
        spread: 0.0,
        color_srgb: [0.0, 0.0, 0.0, 1.0],
        linear_veil_ink: false,
    }];
    let mut wall = frame("Wall", [0.0, 0.0, 500.0, 316.0]);
    wall.children = vec![door];
    let pixel = draw(component(wall), 1.0, Vec::new());
    for row in ROWS {
        let end = SIZE[0] - 1 - lost(row);
        assert_eq!(pixel(end - 3, row), RED_PIXEL, "the door at {row}");
        assert_eq!(pixel(end + 27, row), BLACK_PIXEL, "its shadow at {row}");
        assert_eq!(pixel(end + 33, row), GROUND, "beyond it at {row}");
    }
}
