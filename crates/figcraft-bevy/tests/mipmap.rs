//! The levels of pictures that are drawn much smaller than their file.

mod common;

use bevy::asset::RenderAssetUsages;
use bevy::image::{ImageAddressMode, ImageFilterMode, ImageSampler, ImageSamplerDescriptor};
use bevy::prelude::*;
use bevy::render::render_resource::{Extent3d, TextureDimension, TextureFormat, TextureUsages};
use common::*;
use figcraft_bevy::schema::*;

const CLEAR: [u8; 4] = [0; 4];
const WHITE: [u8; 4] = [255; 4];
const BLACK: [u8; 4] = [0, 0, 0, 255];

struct Shown {
    app: App,
    picture: Handle<Image>,
}

struct Level {
    size: UVec2,
    texels: Vec<[u8; 4]>,
}

fn painted([width, height]: [u32; 2], paint: impl Fn(u32, u32) -> [u8; 4]) -> Image {
    let texels = (0..width * height).flat_map(|at| paint(at % width, at / width));
    let size = Extent3d {
        width,
        height,
        depth_or_array_layers: 1,
    };
    let format = TextureFormat::Rgba8UnormSrgb;
    let usage = RenderAssetUsages::default();
    Image::new(size, TextureDimension::D2, texels.collect(), format, usage)
}

fn whole() -> FillSpec {
    image("a.png", default())
}

/// `picture` in a box so many times smaller.
fn show(picture: Image, shrink: f32, fill: FillSpec) -> Shown {
    let mut app = app(1080, 2400);
    let size = picture.size_f32() / shrink;
    let picture = app.world_mut().resource_mut::<Assets<Image>>().add(picture);
    let mut node = frame("Picture", [0.0, 0.0, size.x, size.y]);
    node.fills = vec![fill];
    spawn_with(&mut app, component(node), [("a.png", picture.clone())]);
    Shown { app, picture }
}

impl Shown {
    fn image(&self) -> &Image {
        let images = self.app.world().resource::<Assets<Image>>();
        images.get(&self.picture).expect("the picture")
    }

    fn paint(&mut self, paint: impl FnOnce(&mut Image)) {
        let mut images = self.app.world_mut().resource_mut::<Assets<Image>>();
        paint(&mut images.get_mut(&self.picture).expect("the picture"));
    }

    /// As Bevy uploads them, one behind the other, with nothing after the last.
    fn levels(&self) -> Vec<Level> {
        let image = self.image();
        let mut rest = image.data.as_deref().expect("texels");
        let levels = (0..image.texture_descriptor.mip_level_count).map(|level| {
            let size = (image.size() >> level).max(UVec2::ONE);
            let (texels, below) = rest.split_at(4 * size.element_product() as usize);
            rest = below;
            let texels = texels.as_chunks().0.to_vec();
            Level { size, texels }
        });
        let levels = levels.collect();
        assert!(rest.is_empty(), "{} bytes too many", rest.len());
        levels
    }
}

#[test]
fn there_are_levels_down_to_one_texel() {
    const PAINT: [u8; 4] = [90, 160, 230, 255];
    for (size, count) in [([64, 64], 7), ([101, 75], 7), ([128, 5], 8), ([1, 37], 6)] {
        let levels = show(painted(size, |_, _| PAINT), 7.0, whole()).levels();
        assert_eq!(levels.len(), count, "{size:?}");
        assert_eq!(levels[count - 1].size, UVec2::ONE);
        for Level {
            size: small,
            texels,
        } in levels
        {
            assert!(texels.iter().all(|it| *it == PAINT), "{size:?} at {small}");
        }
    }
}

/// 188 would be the grey as bright as black and white.
#[test]
fn values_are_averaged_as_figcraft_does_it() {
    let checked = |x: u32, y: u32| [WHITE, BLACK][((x + y) % 2) as usize];
    let levels = show(painted([64, 64], checked), 7.0, whole()).levels();
    for Level { size, texels } in &levels[1..] {
        let is_grey = texels.iter().all(|it| *it == [128, 128, 128, 255]);
        assert!(is_grey, "{:?} at {size}", texels[0]);
    }
}

#[test]
fn the_last_texels_of_an_odd_size_count() {
    let edge = |x: u32, _| if x == 100 { WHITE } else { BLACK };
    let levels = show(painted([101, 64], edge), 7.0, whole()).levels();
    let row = &levels[1].texels[..50];
    assert_eq!(row[48], BLACK);
    // One of the 2.02 texels below it is white.
    assert_eq!(row[49], [126, 126, 126, 255]);
}

#[test]
fn what_is_transparent_darkens_nothing() {
    let blocks = |x: u32, y: u32| [WHITE, CLEAR][((x / 9 + y / 9) % 2) as usize];
    let levels = show(painted([90, 90], blocks), 7.0, whole()).levels();
    for Level { size, texels } in &levels[1..] {
        let is_seen = |x: u32, y: u32| {
            let texel = texels.get((y * size.x + x) as usize);
            x < size.x && texel.is_some_and(|texel| texel[3] > 0)
        };
        for (at, texel) in texels.iter().enumerate() {
            let (x, y) = (at as u32 % size.x, at as u32 / size.x);
            // The sampler mixes it with those next to it.
            if is_seen(x, y) || is_seen(x + 1, y) || is_seen(x, y + 1) {
                assert_eq!(texel[..3], [255; 3], "{x}, {y} of {size}");
            }
        }
    }
}

#[test]
fn a_picture_stays_as_it_is_where_levels_do_not_help() {
    let tiled = FillSpec::Image {
        asset_path: "a.png".into(),
        image_hash: "0".into(),
        scale_mode: ImageScaleMode::Tile,
        crop_transform: None,
        tile_scale: 0.1,
        tint_srgb: None,
        filters: default(),
    };
    let sliced = FillSpec::NineSlice {
        asset_path: "a.png".into(),
        slice: NineSliceSpec {
            border: [8.0; 4],
            max_corner_scale: 1.0,
        },
        tint_srgb: None,
        filters: default(),
    };
    let sizes = [0.5, 1.0, 2.0].map(|shrink| (shrink, whole()));
    for (shrink, fill) in sizes.into_iter().chain([(7.0, tiled), (7.0, sliced)]) {
        let what = format!("{shrink} {fill:?}");
        let shown = show(painted([128, 128], |_, _| WHITE), shrink, fill);
        assert_eq!(shown.levels().len(), 1, "{what}");
        let sampler = &shown.image().sampler;
        assert!(matches!(sampler, ImageSampler::Default), "{what}");
    }
}

#[test]
fn a_picture_the_gpu_draws_on_keeps_its_one_level() {
    let mut target = painted([128, 128], |_, _| WHITE);
    target.texture_descriptor.usage |= TextureUsages::RENDER_ATTACHMENT;
    assert_eq!(show(target, 7.0, whole()).levels().len(), 1);
}

#[test]
fn levels_of_the_file_itself_stay() {
    let mut own = painted([2, 2], |_, _| WHITE);
    own.texture_descriptor.mip_level_count = 2;
    own.data.as_mut().expect("texels").extend([1, 2, 3, 4]);
    let mut shown = show(own, 2.5, whole());
    shown.app.update();
    assert_eq!(shown.levels()[1].texels, [[1, 2, 3, 4]]);
}

#[test]
fn the_sampler_repeats_as_before_and_reads_between_levels() {
    let mut picture = painted([128, 128], |_, _| WHITE);
    picture.sampler = ImageSampler::Descriptor(ImageSamplerDescriptor {
        address_mode_u: ImageAddressMode::Repeat,
        ..default()
    });
    let shown = show(picture, 7.0, whole());
    let ImageSampler::Descriptor(sampler) = &shown.image().sampler else {
        panic!("another sampler");
    };
    assert_eq!(sampler.address_mode_u, ImageAddressMode::Repeat);
    assert_eq!(sampler.address_mode_v, ImageAddressMode::ClampToEdge);
    for filter in [
        sampler.min_filter,
        sampler.mag_filter,
        sampler.mipmap_filter,
    ] {
        assert_eq!(filter, ImageFilterMode::Linear);
    }
}

#[test]
fn a_picture_that_the_game_paints_again_gets_new_levels() {
    const TEXELS: usize = 128 * 128;
    let last = |shown: &Shown| shown.levels()[7].texels[0];
    let mut shown = show(painted([128, 128], |_, _| WHITE), 7.0, whole());
    assert_eq!(last(&shown), WHITE);

    // In place: seen one frame later.
    shown.paint(|image| image.data.as_mut().expect("texels")[..4 * TEXELS].fill(100));
    shown.app.update();
    shown.app.update();
    assert_eq!(last(&shown), [100; 4]);

    // With data of one level: Bevy would look for the others behind it in this very frame.
    shown.paint(|image| image.data = Some(vec![50; 4 * TEXELS]));
    shown.app.update();
    assert_eq!(last(&shown), [50; 4]);

    // With another image, as when its file is loaded again.
    shown.paint(|image| *image = painted([64, 64], |_, _| [25; 4]));
    shown.app.update();
    assert_eq!(shown.levels().len(), 7);
}
