//! Draws on the real GPU and reads the pixels back. Needs a graphics adapter.

#[path = "visual_parity/arc.rs"]
mod arc;
#[path = "visual_parity/arch.rs"]
mod arch;
mod common;
#[path = "visual_parity/gradient_stroke.rs"]
mod gradient_stroke;
#[path = "visual_parity/inner_shadow.rs"]
mod inner_shadow;
#[path = "../examples/render_tree/offscreen.rs"]
mod offscreen;
#[path = "visual_parity/shrunk.rs"]
mod shrunk;
#[path = "visual_parity/stroke.rs"]
mod stroke;
#[path = "visual_parity/text.rs"]
mod text;
#[path = "visual_parity/veil.rs"]
mod veil;

use std::env;

use bevy::asset::RenderAssetUsages;
use bevy::platform::collections::HashMap;
use bevy::prelude::*;
use bevy::render::render_resource::{Extent3d, TextureDimension, TextureFormat};
use common::{RED, component, frame, image, screen, solid};
use figcraft_bevy::schema::{CornerRadii, ImageFilterSpec, TransformSpec, UiNode, UiTree};
use figcraft_bevy::{UiOpacity, UiTreeAsset, spawn_ui_tree};
use offscreen::Offscreen;

const GREEN: [f32; 4] = [0.0, 1.0, 0.0, 1.0];
const BLUE: [f32; 4] = [0.0, 0.0, 1.0, 1.0];
const PLUM: [f32; 4] = [42.0 / 255.0, 33.0 / 255.0, 64.0 / 255.0, 1.0];
const GROUND: [u8; 4] = [0, 0, 255, 255];
const GOLD: [u8; 4] = [230, 170, 60, 255];

/// The pixels of `tree` over blue, at `scale`.
fn draw(tree: UiTree, scale: f32, pictures: Vec<(&str, Image)>) -> impl Fn(u32, u32) -> [u8; 4] {
    draw_at(tree, scale, pictures, 1.0)
}

fn draw_at(
    tree: UiTree,
    scale: f32,
    pictures: Vec<(&str, Image)>,
    opacity: f32,
) -> impl Fn(u32, u32) -> [u8; 4] {
    let design = Vec2::from(tree.design_size);
    let size = (design * scale).as_uvec2();
    let blue = Color::srgb(0.0, 0.0, 1.0);
    let mut stage = Offscreen::new(&env::temp_dir(), size, design, blue);
    let world = stage.world();
    let mut images = HashMap::default();
    for (path, picture) in pictures {
        let handle = world.resource_mut::<Assets<Image>>().add(picture);
        images.insert(path.to_string(), handle);
    }
    let sets = HashMap::default();
    let ui = spawn_ui_tree(&mut world.commands(), &UiTreeAsset { tree, images, sets });
    world.commands().entity(ui.root).insert(UiOpacity(opacity));
    world.flush();
    let picture = stage.capture().expect("a picture");
    assert_eq!(picture.size(), size);
    move |x, y| {
        let pixel = picture.get_color_at(x, y).expect("a pixel in the picture");
        pixel.to_srgba().to_u8_array()
    }
}

fn filled(name: &str, rect: [f32; 4], color: [f32; 4]) -> UiNode {
    let mut node = frame(name, rect);
    node.fills = vec![solid(color)];
    node
}

fn gold() -> Image {
    let size = Extent3d {
        width: 8,
        height: 8,
        depth_or_array_layers: 1,
    };
    Image::new_fill(
        size,
        TextureDimension::D2,
        &GOLD,
        TextureFormat::Rgba8UnormSrgb,
        RenderAssetUsages::default(),
    )
}

/// 100 × 100, red on the left, a picture on the right, cut to `radii` and turned about its middle.
fn draw_clipped(radii: CornerRadii, rotation: f32) -> impl Fn(u32, u32) -> [u8; 4] {
    let mut coin = frame("Coin", [50.0, 0.0, 50.0, 100.0]);
    coin.fills = vec![image("gold.png", default())];
    let mut window = frame("Window", [0.0, 0.0, 100.0, 100.0]);
    window.clip_children = true;
    window.radii = radii;
    window.transform = Some(TransformSpec {
        rotation,
        scale: [1.0; 2],
    });
    window.children = vec![filled("Paint", [0.0, 0.0, 50.0, 100.0], RED), coin];
    let mut card = frame("Card", [0.0, 0.0, 100.0, 100.0]);
    card.children = vec![window];
    draw(component(card), 1.0, vec![("gold.png", gold())])
}

#[test]
fn a_screen_is_drawn_from_its_top_edge_in_its_own_colours() {
    let bar = filled("Bar", [0.0, 0.0, 1080.0, 100.0], RED);
    let card = filled("Card", [100.0, 2300.0, 50.0, 100.0], PLUM);
    let pixel = draw(screen(vec![bar, card]), 1.0, Vec::new());
    assert_eq!(pixel(0, 0), [255, 0, 0, 255], "y 0 is the first row");
    assert_eq!(pixel(1079, 99), [255, 0, 0, 255]);
    assert_eq!(pixel(500, 100), GROUND, "the ground");
    assert_eq!(pixel(100, 2399), [42, 33, 64, 255], "the last row");
    assert_eq!(pixel(99, 2399), GROUND);
}

#[test]
fn a_component_grows_with_the_scale() {
    let mut card = filled("Card", [40.0, 40.0, 60.0, 30.0], GREEN);
    card.children = vec![filled("Dot", [50.0, 20.0, 10.0, 10.0], RED)];
    let pixel = draw(component(card), 3.0, Vec::new());
    assert_eq!(pixel(0, 0), [0, 255, 0, 255], "at its own corner");
    assert_eq!(pixel(149, 60), [0, 255, 0, 255]);
    assert_eq!(pixel(150, 60), [255, 0, 0, 255]);
    assert_eq!(pixel(179, 89), [255, 0, 0, 255]);
}

#[test]
fn the_filter_shader_draws_what_the_exporter_bakes() {
    let filters = ImageFilterSpec {
        exposure: -0.2,
        saturation: -0.65,
        ..default()
    };
    let mut medallion = frame("Medallion", [0.0, 0.0, 32.0, 32.0]);
    medallion.fills = vec![image("gold.png", filters)];
    let pixel = draw(component(medallion), 1.0, vec![("gold.png", gold())]);
    let baked = filters.apply_pixel_rgba8(GOLD);
    assert_ne!(baked, GOLD);
    let drawn = pixel(16, 16);
    let is_near = drawn.iter().zip(baked).all(|(a, b)| a.abs_diff(b) <= 1);
    assert!(is_near, "drawn {drawn:?}, baked {baked:?}");
}

#[test]
fn a_round_box_cuts_the_colours_and_pictures_in_it() {
    let pixel = draw_clipped(CornerRadii::all(50.0), 0.0);
    for [x, y] in [[8, 8], [91, 8], [8, 91], [91, 91]] {
        assert_eq!(pixel(x, y), GROUND, "the corner at {x}, {y}");
    }
    assert_eq!(pixel(20, 20), [255, 0, 0, 255], "in the circle");
    assert_eq!(pixel(1, 50), [255, 0, 0, 255], "up to its edge");
    assert_eq!(pixel(79, 79), GOLD);
    assert_eq!(pixel(98, 50), GOLD);
}

#[test]
fn a_turned_box_cuts_its_own_corner() {
    let radii = CornerRadii {
        top_left: 50.0,
        ..default()
    };
    let pixel = draw_clipped(radii, std::f32::consts::FRAC_PI_2);
    assert_eq!(pixel(91, 8), GROUND, "its top left is at the top right");
    assert_eq!(pixel(1, 1), [255, 0, 0, 255], "its left is at the top");
    assert_eq!(pixel(1, 98), GOLD);
    assert_eq!(pixel(98, 98), GOLD);
}

/// A red box that hides a blue one, both in a group of half the opacity.
fn faded_group(rect: [f32; 4]) -> UiNode {
    let [_, _, width, height] = rect;
    let mut group = frame("Group", rect);
    group.opacity = 0.5;
    group.children = vec![
        filled("Below", [0.0, 0.0, width, height], BLUE),
        filled("Above", [0.0, 0.0, width, height], RED),
    ];
    group
}

#[test]
fn a_faded_group_shows_nothing_it_covers() {
    let mut card = filled("Card", [0.0, 0.0, 200.0, 100.0], GREEN);
    let mut outer = faded_group([110.0, 10.0, 80.0, 80.0]);
    outer.children.push(faded_group([20.0, 20.0, 40.0, 40.0]));
    outer.children[1].fills = vec![solid(PLUM)];
    card.children = vec![faded_group([10.0, 10.0, 80.0, 80.0]), outer];
    let pixel = draw(component(card), 1.0, Vec::new());
    assert_eq!(pixel(5, 5), [0, 255, 0, 255], "the card");
    let [red, green, blue, _] = pixel(50, 50);
    assert!(
        red > 100 && green > 100 && blue == 0,
        "{red}, {green}, {blue}"
    );
    assert_eq!(pixel(11, 11), pixel(88, 88), "the same up to its edges");
    let [ring_red, ..] = pixel(120, 50);
    let [inner_red, _, inner_blue, _] = pixel(150, 50);
    assert!(inner_blue < 80, "only the plum: {inner_blue}");
    assert!(
        inner_red > ring_red + 40,
        "a group in it: {ring_red}, {inner_red}"
    );
}

#[test]
fn a_group_fades_on_with_its_tree() {
    let lone = |opacity: f32| {
        let mut group = faded_group([0.0, 0.0, 50.0, 50.0]);
        group.opacity = opacity;
        group
    };
    let mut tree = component(frame("Card", [0.0, 0.0, 50.0, 50.0]));
    tree.root.children = vec![lone(0.25)];
    let wanted = draw(tree.clone(), 1.0, Vec::new())(25, 25);
    tree.root.children = vec![lone(0.5)];
    let faded = draw_at(tree, 1.0, Vec::new(), 0.5)(25, 25);
    assert_eq!(faded, wanted);
}
