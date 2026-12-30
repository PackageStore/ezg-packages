//! Pictures that are drawn much smaller than their file.

use std::env;

use bevy::asset::RenderAssetUsages;
use bevy::image::ToExtents;
use bevy::platform::collections::HashMap;
use bevy::prelude::*;
use bevy::render::render_resource::{TextureDimension, TextureFormat};
use bevy::ui::UiTransform;
use figcraft_bevy::schema::CornerRadii;
use figcraft_bevy::{UiTreeAsset, spawn_ui_tree};

use super::common::{component, frame, image};
use super::offscreen::Offscreen;

const FILE: u32 = 448;
const SHRINK: u32 = 7;
/// What FigCraft shows for the weave: the means of the values in the file.
const MEANS: [[u8; 4]; 2] = [[128, 128, 128, 255], [128, 0, 128, 255]];

/// Black and white texels by turns on the left, red and blue ones on the right.
fn woven() -> Image {
    let mut weave = Image::new_fill(
        UVec2::splat(FILE).to_extents(),
        TextureDimension::D2,
        &[255; 4],
        TextureFormat::Rgba8UnormSrgb,
        RenderAssetUsages::default(),
    );
    for at in 0..FILE * FILE {
        let (x, y) = (at % FILE, at / FILE);
        let threads = match x < FILE / 2 {
            true => [Color::WHITE, Color::BLACK],
            false => [Color::srgb(1.0, 0.0, 0.0), Color::srgb(0.0, 0.0, 1.0)],
        };
        let thread = threads[((x + y) % 2) as usize];
        weave.set_color_at(x, y, thread).expect("a texel");
    }
    weave
}

/// Draws the weave in a box of `size`, which round corners cut where a material has to draw it. Then
/// scales it down when it is not that small yet.
fn assert_is_smooth(size: u32, is_clipped: bool) {
    let small = FILE / SHRINK;
    let rect = [0.0, 0.0, size as f32, size as f32];
    let mut weave = frame("Weave", rect);
    weave.fills = vec![image("weave.png", default())];
    let mut card = frame("Card", rect);
    card.clip_children = is_clipped;
    card.radii = CornerRadii::all(if is_clipped { 8.0 } else { 0.0 });
    card.children = vec![weave];

    let frame = UVec2::splat(size);
    let mut stage = Offscreen::new(&env::temp_dir(), frame, frame.as_vec2(), Color::BLACK);
    let world = stage.world();
    let picture = world.resource_mut::<Assets<Image>>().add(woven());
    let asset = UiTreeAsset {
        tree: component(card),
        images: HashMap::from_iter([("weave.png".to_string(), picture)]),
        sets: default(),
    };
    let root = spawn_ui_tree(&mut world.commands(), &asset).root;
    world.flush();
    let mut shot = stage.capture().expect("a picture");
    if size > small {
        let scale = Vec2::splat(small as f32 / size as f32);
        let mut card = stage.world().entity_mut(root);
        card.insert(UiTransform::from_scale(scale));
        shot = stage.capture().expect("a smaller picture");
    }

    let middle = (size - small) / 2;
    for (side, mean) in MEANS.into_iter().enumerate() {
        let left = middle + side as u32 * small / 2;
        for (x, y) in (12..20).flat_map(|x| (12..52).map(move |y| (x, y))) {
            let pixel = shot.get_color_at(left + x, middle + y).expect("a pixel");
            let pixel = pixel.to_srgba().to_u8_array();
            let is_near = pixel.iter().zip(mean).all(|(a, b)| a.abs_diff(b) <= 1);
            assert!(is_near, "{pixel:?} for {mean:?}, clipped: {is_clipped}");
        }
    }
}

#[test]
fn a_small_picture_shows_all_texels_of_its_file() {
    assert_is_smooth(FILE / SHRINK, false);
    assert_is_smooth(FILE / SHRINK, true);
}

#[test]
fn a_picture_that_was_drawn_before_shows_all_when_it_shrinks() {
    assert_is_smooth(FILE, false);
    assert_is_smooth(FILE, true);
}
