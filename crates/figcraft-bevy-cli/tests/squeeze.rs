//! Plates in boxes that are smaller than their picture.

mod common;

use std::collections::HashSet;
use std::fs;

use common::{Picture, layer, open, picture, plate_pixels, slices};
use figcraft_bevy_cli::export::{Exported, MANIFEST, Options, export};
use figcraft_bevy_schema::{BridgeManifest, DESIGN_FRAME, FillSpec, NineSliceSpec, UiTree};
use image::{GenericImageView, Rgba, RgbaImage};
use serde_json::json;
use tempfile::{TempDir, tempdir};

/// A plate as the export leaves it to Bevy.
struct Exposed {
    design: [f32; 2],
    file: String,
    pixels: RgbaImage,
    slice: NineSliceSpec,
}

impl Exposed {
    /// Design units per pixel of a corner, as `compute_texture_slices` of `bevy_ui_render` has it.
    fn corner_scale(&self) -> f32 {
        let (width, height) = self.pixels.dimensions();
        let fit = [width, height].map(|side| side as f32);
        let fit = (self.design[0] / fit[0]).min(self.design[1] / fit[1]);
        fit.min(self.slice.max_corner_scale)
    }

    fn size(&self) -> [u32; 2] {
        self.pixels.dimensions().into()
    }

    /// Every side keeps a middle, so that the slicer never divides by zero.
    fn has_a_middle(&self) -> bool {
        let [left, top, right, bottom] = self.slice.border;
        let [width, height] = self.size().map(|side| side as f32);
        left + right < width && top + bottom < height
    }
}

/// A screen with one plate per box, each cut from `art` with corners of `corner` pixels drawn `scale` times as large.
fn run(art: &Picture, corner: f64, scale: f64, boxes: &[[f64; 2]], out: &TempDir) -> Exported {
    let ids: Vec<u64> = (1..=boxes.len() as u64).map(|at| at * 100).collect();
    let screen = [0.0, 0.0, 1080.0, 2400.0];
    let mut layers = vec![layer(
        2,
        "frame",
        "Screen",
        screen,
        json!({"children": ids}),
    )];
    for (id, [width, height]) in ids.iter().zip(boxes) {
        let children: Vec<u64> = (id + 1..id + 10).collect();
        let more = json!({"parent": 2, "children": children});
        layers.push(layer(
            *id,
            "frame",
            "Plate",
            [0.0, 0.0, *width, *height],
            more,
        ));
        let mut cells = slices(id + 1, *id, art, corner, 1.0);
        for cell in &mut cells {
            for side in ["width", "height"] {
                cell[side] = json!(cell[side].as_f64().unwrap() * scale);
            }
        }
        layers.extend(cells);
    }
    let options = Options {
        out_layout: out.path().into(),
        out_assets: out.path().into(),
        frame: DESIGN_FRAME,
        screens: Vec::new(),
        components: false,
        exclude_layers: Vec::new(),
        force: false,
    };
    export(&open(layers, &[art]), "plates.figcraft", &options).unwrap()
}

fn plates(art: &Picture, corner: f64, scale: f64, boxes: &[[f64; 2]]) -> Vec<Exposed> {
    let out = tempdir().unwrap();
    run(art, corner, scale, boxes, &out);
    let manifest = fs::read(out.path().join(MANIFEST)).unwrap();
    let manifest: BridgeManifest = serde_json::from_slice(&manifest).unwrap();
    let tree = fs::read(out.path().join(&manifest.screens[0].path)).unwrap();
    let tree: UiTree = serde_json::from_slice(&tree).unwrap();
    let exposed = tree.root.children.iter().map(|node| {
        let [
            FillSpec::NineSlice {
                asset_path, slice, ..
            },
        ] = node.fills.as_slice()
        else {
            panic!("{:?} is no plate", node.fills);
        };
        let rect = node.layout.rect();
        Exposed {
            design: [rect.width, rect.height],
            file: asset_path.clone(),
            pixels: image::open(out.path().join(asset_path))
                .unwrap()
                .into_rgba8(),
            slice: *slice,
        }
    });
    let exposed: Vec<_> = exposed.collect();
    let listed = manifest
        .assets
        .iter()
        .map(|it| (&it.image.path, it.image.pixel_size));
    let shown: HashSet<_> = exposed.iter().map(|it| (&it.file, it.size())).collect();
    assert_eq!(listed.collect::<HashSet<_>>(), shown);
    exposed
}

/// The four corners of `corner` pixels, one after the other.
fn corners(pixels: &RgbaImage, corner: u32) -> Vec<RgbaImage> {
    let (right, bottom) = (pixels.width() - corner, pixels.height() - corner);
    [(0, 0), (right, 0), (0, bottom), (right, bottom)]
        .map(|(x, y)| pixels.view(x, y, corner, corner).to_image())
        .to_vec()
}

#[test]
fn corners_that_fill_the_box_lose_the_whole_middle() {
    let art = plate_pixels(68, 28.0, 6);
    let [knob] = plates(&picture(&art), 28.0, 1.0, &[[56.0, 56.0]])
        .try_into()
        .ok()
        .unwrap();
    assert_eq!(knob.size(), [56, 56]);
    assert_eq!(knob.corner_scale(), 1.0);
    assert_eq!(corners(&knob.pixels, 28), corners(&art, 28));
    assert_eq!(knob.slice.border, [28.0, 28.0, 27.0, 27.0]);
    assert!(knob.has_a_middle());
}

#[test]
fn plates_of_one_size_share_a_squeezed_picture() {
    let art = plate_pixels(42, 15.0, 4);
    let boxes = [[34.0, 34.0], [40.0, 40.0], [34.0, 34.0]];
    let badges = plates(&picture(&art), 15.0, 1.0, &boxes);
    let sizes: Vec<_> = badges.iter().map(Exposed::size).collect();
    assert_eq!(sizes, [[34, 34], [40, 40], [34, 34]]);
    assert_eq!(badges[0].file, badges[2].file);
    for badge in &badges {
        assert_eq!(badge.corner_scale(), 1.0);
        assert_eq!(badge.slice.border, [15.0; 4]);
        assert_eq!(corners(&badge.pixels, 15), corners(&art, 15));
    }
}

#[test]
fn a_box_as_large_as_the_picture_keeps_it() {
    let art = picture(&plate_pixels(68, 28.0, 6));
    for plate in plates(&art, 28.0, 1.0, &[[68.0, 68.0], [68.4, 300.0]]) {
        assert_eq!(plate.file, format!("{}.png", art.hash));
        assert_eq!(plate.slice.border, [28.0; 4]);
        assert_eq!(plate.slice.max_corner_scale, 1.0);
    }
}

#[test]
fn only_the_side_that_is_too_short_is_squeezed() {
    let art = picture(&plate_pixels(68, 28.0, 6));
    let boxes = [[300.0, 60.7], [56.0, 90.0]];
    let [wide, high] = plates(&art, 28.0, 1.0, &boxes).try_into().ok().unwrap();
    assert_eq!((wide.size(), wide.corner_scale()), ([68, 60], 1.0));
    assert_eq!(wide.slice.border, [28.0; 4]);
    assert_eq!((high.size(), high.corner_scale()), ([56, 68], 1.0));
    assert_eq!(high.slice.border, [28.0, 28.0, 27.0, 28.0]);
}

#[test]
fn a_picture_finer_than_the_design_is_measured_in_its_own_pixels() {
    let art = picture(&plate_pixels(84, 30.0, 8));
    let boxes = [[34.0, 34.0], [42.0, 42.0]];
    let [small, large] = plates(&art, 30.0, 0.5, &boxes).try_into().ok().unwrap();
    assert_eq!((small.size(), small.corner_scale()), ([68, 68], 0.5));
    assert_eq!((large.size(), large.corner_scale()), ([84, 84], 0.5));
}

/// FigCraft lets them lie over each other. Here they get smaller together and stay round.
#[test]
fn corners_that_do_not_fit_get_smaller_until_they_do() {
    let art = plate_pixels(68, 28.0, 6);
    let boxes = [[40.0, 40.0], [300.0, 42.0]];
    let small = plates(&picture(&art), 28.0, 1.0, &boxes);
    assert_eq!(small[0].size(), [56, 56]);
    assert_eq!(small[1].size(), [68, 56]);
    for (plate, side) in small.iter().zip([40.0, 42.0]) {
        assert!(plate.has_a_middle());
        assert!((plate.corner_scale() - side / 56.0).abs() < 1e-6);
        assert_eq!(corners(&plate.pixels, 28), corners(&art, 28));
    }
}

/// Between corners of 2 pixels a middle of 4: a clear column in the first half, another colour in the second.
#[test]
fn a_squeezed_middle_mixes_only_what_shows() {
    let art = RgbaImage::from_fn(8, 8, |x, _| match x {
        3 => Rgba([0, 0, 0, 0]),
        5 => Rgba([100, 0, 40, 255]),
        _ => Rgba([200, 80, 40, 255]),
    });
    let [plate] = plates(&picture(&art), 2.0, 1.0, &[[6.0, 8.0]])
        .try_into()
        .ok()
        .unwrap();
    let row: Vec<_> = (0..6).map(|x| plate.pixels.get_pixel(x, 4).0).collect();
    let (ground, half) = ([200, 80, 40, 255], [200, 80, 40, 128]);
    let mixed = [150, 40, 40, 255];
    assert_eq!(row, [ground, ground, half, mixed, ground, ground]);
}

#[test]
fn a_second_export_does_not_write_a_squeezed_picture_again() {
    let art = picture(&plate_pixels(42, 15.0, 4));
    let out = tempdir().unwrap();
    let boxes = [[34.0, 34.0], [90.0, 90.0]];
    let first = run(&art, 15.0, 1.0, &boxes, &out);
    assert_eq!((first.images, first.images_written), (2, 2));
    let again = run(&art, 15.0, 1.0, &boxes, &out);
    assert_eq!((again.images, again.images_written), (2, 0));
    assert!(again.left_over.is_empty());
}
