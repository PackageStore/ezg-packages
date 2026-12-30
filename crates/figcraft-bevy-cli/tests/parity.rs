//! Scores, sheets and the drawing of the design that a capture is held against.

mod common;

use std::fs;
use std::path::Path;
use std::process::Command;

use common::{design, in_linear_light, is_installed, layer, solid};
use figcraft_bevy_cli::parity::{
    DesignLayer, Region, compare, flatten, over_game, over_linear_game, sheet, write_webp,
};
use image::{ImageFormat, Rgb, RgbImage, Rgba, RgbaImage};
use serde_json::json;
use tempfile::tempdir;

/// Waves without a flat part, so that every window has something to compare.
fn waves(width: u32, height: u32) -> RgbImage {
    RgbImage::from_fn(width, height, |x, y| {
        let wave = |step: f64| (127.0 + 100.0 * (step / 3.0).sin()) as u8;
        Rgb([wave(x.into()), wave(y.into()), wave(f64::from(x + y))])
    })
}

#[test]
fn the_same_picture_scores_one() {
    let picture = waves(50, 30);
    let parity = compare(&picture, &picture, 20).unwrap();
    assert!((parity.ssim - 1.0).abs() < 1e-6, "{}", parity.ssim);
    assert_eq!((parity.mean_delta, parity.max_delta), (0.0, 0));
    let last = parity.tiles.last().unwrap().region;
    assert_eq!(parity.tiles.len(), 6, "3 columns, 2 rows");
    assert_eq!(last, "40,20,10,10".parse::<Region>().unwrap());
}

#[test]
fn flat_pictures_score_as_the_formula_says() {
    let [dark, light] = [100, 120].map(|it| RgbImage::from_pixel(24, 24, Rgb([it; 3])));
    let parity = compare(&dark, &light, 24).unwrap();
    let c1 = (0.01_f64 * 255.0).powi(2);
    let expected = (2.0 * 100.0 * 120.0 + c1) / (100.0 * 100.0 + 120.0 * 120.0 + c1);
    assert!((parity.ssim - expected).abs() < 1e-3, "{}", parity.ssim);
    assert_eq!((parity.mean_delta, parity.max_delta), (20.0, 20));
}

#[test]
fn a_fault_lowers_the_score_of_its_tile_alone() {
    let picture = waves(120, 80);
    let mut broken = picture.clone();
    for (x, y) in (50..70).flat_map(|x| (50..70).map(move |y| (x, y))) {
        broken.put_pixel(x, y, Rgb([0, 0, 0]));
    }
    let parity = compare(&picture, &broken, 40).unwrap();
    let low: Vec<_> = parity.tiles.iter().filter(|it| it.ssim < 0.99).collect();
    let [tile] = low[..] else {
        panic!("one tile, not {low:?}");
    };
    assert_eq!((tile.region.x, tile.region.y), (40, 40));

    let limit = parity.ssim - 0.01;
    assert!(tile.ssim < limit, "the whole picture hides the bad tile");
    assert!(parity.passes(limit, None) && parity.passes(limit, Some(1)));
    assert!(!parity.passes(limit, Some(0)));
    assert!(!parity.passes(parity.ssim + 0.001, Some(100)));
}

#[test]
fn bad_tiles_come_worst_first() {
    let picture = waves(120, 40);
    let mut broken = picture.clone();
    for (x, y) in (45..75).flat_map(|x| (5..35).map(move |y| (x, y))) {
        broken.put_pixel(x, y, Rgb([0, 0, 0]));
        broken.put_pixel(x / 3 + 85, y / 3 + 5, Rgb([0, 0, 0]));
    }
    let bad = compare(&picture, &broken, 40).unwrap().bad_tiles(0.99);
    let left: Vec<u32> = bad.iter().map(|tile| tile.region.x).collect();
    assert_eq!(left, [40, 80]);
}

#[test]
fn pictures_of_two_sizes_are_an_error() {
    let error = compare(&waves(20, 20), &waves(20, 21), 10).unwrap_err();
    assert!(error.to_string().contains("20 x 21"), "{error}");
}

#[test]
fn a_sheet_holds_both_pictures_their_difference_and_the_zooms() {
    let [a, b] = [10, 30].map(|it| RgbImage::from_pixel(200, 100, Rgb([it, 0, 0])));
    let parity = compare(&a, &b, 100).unwrap();
    let zoom = "20,10,100,30".parse().unwrap();
    let picture = sheet([&a, &b], &parity, 0.0, &[zoom]).unwrap();
    let (gap, head) = (4, 18);
    assert_eq!(picture.width(), 3 * 200 + 2 * gap);
    assert_eq!(picture.height(), head + 100 + gap + 60);
    for y in [head + 50, head + 100 + gap + 30] {
        let at = |panel: u32| picture.get_pixel(panel * (200 + gap) + 100, y).0;
        assert_eq!([at(0), at(1), at(2)], [[10, 0, 0], [30, 0, 0], [80, 0, 0]]);
    }
    let wide = "0,0,101,10".parse().unwrap();
    assert!(sheet([&a, &b], &parity, 0.0, &[wide]).is_err());
}

#[test]
fn sheets_are_webp_and_nothing_else() {
    let folder = tempdir().unwrap();
    let picture = waves(30, 20);
    let file = folder.path().join("sheet.webp");
    write_webp(&file, &picture).unwrap();
    let bytes = fs::read(&file).unwrap();
    assert_eq!(image::guess_format(&bytes).unwrap(), ImageFormat::WebP);
    assert_eq!(
        image::load_from_memory(&bytes).unwrap().into_rgb8(),
        picture
    );
    let png = folder.path().join("sheet.png");
    assert!(write_webp(&png, &picture).is_err());
    assert!(!png.exists());
}

#[test]
fn a_design_is_flattened_as_figcraft_mixes() {
    let half = RgbaImage::from_pixel(1, 1, Rgba([200, 100, 0, 128]));
    assert_eq!(flatten(&half, [0, 0, 100]).get_pixel(0, 0).0, [100, 50, 50]);
}

#[test]
fn a_linear_game_may_mix_either_way_and_no_further() {
    let ui = RgbaImage::from_fn(256, 18, |x, y| {
        let ink = (y * 15) as u8;
        Rgba([ink, 255 - ink, 90, x as u8])
    });
    for ground in [[0; 3], [40, 128, 210], [255; 3]] {
        let linear = |x, y| in_linear_light(*ui.get_pixel(x, y), ground);
        let linear = RgbImage::from_fn(ui.width(), ui.height(), linear);
        for game in [linear, flatten(&ui, ground)] {
            let nearest = over_linear_game(&ui, &game).unwrap();
            let parity = compare(&nearest, &game, 256).unwrap();
            assert!(parity.max_delta <= 1, "{ground:?}: {}", parity.max_delta);
        }
    }

    let shadow = RgbaImage::from_pixel(1, 1, Rgba([0, 0, 0, 128]));
    let white = RgbImage::from_pixel(1, 1, Rgb([255; 3]));
    let seen = |design: RgbImage| design.get_pixel(0, 0).0[0];
    assert_eq!(seen(over_linear_game(&shadow, &white).unwrap()), 187);
    assert_eq!(seen(over_game(&shadow, &white).unwrap()), 127, "sRGB alone");
}

/// A card with a child that stands out of it, and one that only stands for what the game draws.
fn write_card(file: &Path) {
    let part = |id: u64, name: &str, rect, role: &str| {
        let data = json!({"parent": 2, "fills": solid(), "plugin_data": {"role": role}});
        layer(id, "rectangle", name, rect, data)
    };
    let card = json!({"children": [3, 4]});
    let layers = vec![
        layer(2, "component", "Card", [100.0, 50.0, 40.0, 30.0], card),
        part(3, "Art", [20.0, 0.0, 60.0, 30.0], ""),
        part(
            4,
            "Scene",
            [0.0, 0.0, 10.0, 30.0],
            "placeholder-not-exported",
        ),
    ];
    fs::write(file, design(layers, &[])).unwrap();
}

#[test]
fn the_design_is_drawn_at_its_box_without_placeholders() {
    if !is_installed() {
        return;
    }
    let folder = tempdir().unwrap();
    let file = folder.path().join("card.figcraft");
    write_card(&file);
    let before = fs::read(&file).unwrap();
    for name in ["Card", "2"] {
        let card = DesignLayer::open(&file, name).unwrap();
        let picture = card.draw(80, false).unwrap();
        assert_eq!(
            picture.dimensions(),
            (80, 60),
            "cut at the box, twice as large"
        );
        assert_eq!(
            picture.get_pixel(5, 30).0[3],
            0,
            "the placeholder is hidden"
        );
        assert_eq!(picture.get_pixel(60, 30).0[3], 255);
    }
    assert_eq!(fs::read(&file).unwrap(), before, "the file stays as it is");
    let error = DesignLayer::open(&file, "Cart").err().unwrap();
    assert!(error.to_string().contains("Cart"), "{error}");
}

#[test]
fn the_command_fails_below_the_limit_and_writes_the_sheet() {
    let folder = tempdir().unwrap();
    let path = |name: &str| folder.path().join(name);
    waves(60, 60).save(path("design.png")).unwrap();
    RgbImage::new(60, 60).save(path("game.png")).unwrap();
    let mut speck = waves(60, 60);
    (0..6).for_each(|x| speck.put_pixel(x, 0, Rgb([0, 0, 0])));
    speck.save(path("speck.png")).unwrap();
    let status = |capture: &str, more: &[&str]| {
        let status = Command::new(env!("CARGO_BIN_EXE_figcraft-bevy"))
            .arg("check-parity")
            .arg(path(capture))
            .arg("--reference")
            .arg(path("design.png"))
            .arg("--out")
            .arg(path("sheet.webp"))
            .args(more)
            .status();
        status.unwrap().code()
    };
    assert_eq!(status("design.png", &[]), Some(0));
    assert_eq!(status("game.png", &[]), Some(1));
    assert!(path("sheet.webp").is_file());
    assert_eq!(status("missing.png", &[]), Some(2));

    let tiles = |most: &'static str| ["--tile", "10", "--max-bad-tiles", most];
    assert_eq!(status("speck.png", &[]), Some(0));
    assert_eq!(status("speck.png", &tiles("36")), Some(0));
    assert_eq!(status("speck.png", &tiles("0")), Some(1));
}
