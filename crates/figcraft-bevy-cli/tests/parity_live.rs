//! Captures over a live 3D view: what the design leaves open, and what the game does not show of it.

mod common;

use std::fs;
use std::path::{Path, PathBuf};
use std::process::Command;

use common::{design, in_linear_light, is_installed, layer, picture, radius, slices, solid};
use figcraft_bevy_cli::parity::{
    DesignLayer, Region, compare_where, flatten, is_covered, over_game, over_linear_game,
};
use image::{Rgb, RgbImage, Rgba, RgbaImage};
use serde_json::{Value, json};
use tempfile::tempdir;

const OPEN: Rgba<u8> = Rgba([0, 0, 0, 0]);

/// A view without a flat part.
fn view(x: u32, y: u32) -> [u8; 3] {
    [x * 7 + y * 3, x * 2 + y * 11, x * 5 + y].map(|it| (it % 256) as u8)
}

/// A design of 120 x 80 with a panel in the left half and a veil in the right one, under a row that is open.
fn panel_and_veil() -> RgbaImage {
    RgbaImage::from_fn(120, 80, |x, y| match (x, y) {
        (_, 0..40) => OPEN,
        (0..60, _) => Rgba([200, 160, 90, 255]),
        _ => Rgba([10, 20, 30, 153]),
    })
}

/// The game that shows `ui` over the view.
fn played(ui: &RgbaImage) -> RgbImage {
    RgbImage::from_fn(ui.width(), ui.height(), |x, y| {
        let pixel = RgbaImage::from_pixel(1, 1, *ui.get_pixel(x, y));
        *flatten(&pixel, view(x, y)).get_pixel(0, 0)
    })
}

#[test]
fn a_design_over_the_view_of_the_game_is_the_capture() {
    let ui = panel_and_veil();
    let game = played(&ui);
    let design = over_game(&ui, &game).unwrap();
    let parity = compare_where(&design, &game, 40, |tile| is_covered(&ui, tile)).unwrap();
    assert!(parity.max_delta <= 1, "{}", parity.max_delta);
    assert!(parity.passes(0.999, Some(0)));
    let rows: Vec<u32> = parity.tiles.iter().map(|tile| tile.region.y).collect();
    assert_eq!(rows, [40; 3], "open tiles have no score");
}

#[test]
fn a_fault_of_the_ui_shows_over_any_view() {
    let ui = panel_and_veil();
    let mut game = played(&ui);
    game.put_pixel(20, 60, Rgb([190, 160, 90]));
    game.put_pixel(80, 60, Rgb([255, 255, 255]));
    game.put_pixel(80, 10, Rgb([255, 255, 255]));
    let design = over_game(&ui, &game).unwrap();
    assert_eq!(design.get_pixel(20, 60).0, [200, 160, 90], "opaque");
    assert_eq!(
        design.get_pixel(80, 60).0,
        [108, 114, 120],
        "the veil over white"
    );
    assert_eq!(design.get_pixel(80, 10).0, [255; 3], "open");
}

#[test]
fn a_comparison_of_nothing_is_an_error() {
    let ui = RgbaImage::from_pixel(40, 40, OPEN);
    let game = played(&ui);
    let design = over_game(&ui, &game).unwrap();
    let nothing = compare_where(&design, &game, 40, |tile| is_covered(&ui, tile));
    assert!(nothing.is_err(), "it would pass");
    assert!(over_game(&ui, &RgbImage::new(40, 41)).is_err());
}

/// A screen with a stand-in ground, and on it a panel without paint around a button, a plate without paint and a text.
fn write_screen(file: &Path) {
    let plate = picture(&RgbaImage::from_pixel(12, 12, Rgba([200, 160, 90, 255])));
    let bare = |more: Value| {
        let mut all = json!({
            "parent": 2, "fills": solid(), "strokes": solid(), "plugin_data": {"noPaint": "1"},
            "effects": [{
                "type": "dropShadow", "visible": true, "radius": 4.0, "spread": 0.0, "offset": [0.0, 4.0],
                "color": {"r": 0.0, "g": 0.0, "b": 0.0, "a": 1.0},
            }],
        });
        common::merge(&mut all, more);
        all
    };
    let mut layers = vec![
        layer(
            2,
            "frame",
            "Screen",
            [100.0, 50.0, 100.0, 200.0],
            json!({"children": [3, 5], "fills": solid()}),
        ),
        layer(
            3,
            "frame",
            "Panel",
            [10.0, 20.0, 80.0, 60.0],
            bare(json!({"children": [4]})),
        ),
        layer(
            4,
            "rectangle",
            "Button",
            [10.0, 20.0, 40.0, 20.0],
            json!({"parent": 3, "fills": solid()}),
        ),
        layer(
            5,
            "frame",
            "Plate",
            [10.0, 120.0, 12.0, 12.0],
            bare(json!({"children": (10..19).collect::<Vec<_>>(), "fills": []})),
        ),
    ];
    layers.extend(slices(10, 5, &plate, 4.0, 4.0));
    fs::write(file, design(layers, &[&plate])).unwrap();
}

#[test]
fn layers_without_paint_are_drawn_without_it() {
    if !is_installed() {
        return;
    }
    let folder = tempdir().unwrap();
    let file = folder.path().join("screen.figcraft");
    write_screen(&file);
    let before = fs::read(&file).unwrap();
    let screen = DesignLayer::open(&file, "Screen").unwrap();
    let alpha = |picture: &RgbaImage, x, y| picture.get_pixel(x, y).0[3];

    let ground = screen.draw(100, false).unwrap();
    assert_eq!(alpha(&ground, 5, 5), 255, "the root keeps its paint");

    let overlay = screen.draw(100, true).unwrap();
    assert_eq!(overlay.dimensions(), (100, 200));
    assert_eq!(alpha(&overlay, 50, 50), 255, "the button");
    for (x, y) in [(5, 5), (15, 25), (10, 50), (50, 82), (16, 126)] {
        assert_eq!(alpha(&overlay, x, y), 0, "{x},{y}");
    }
    assert_eq!(fs::read(&file).unwrap(), before, "the file stays as it is");
}

#[test]
fn a_part_of_a_layer_has_a_region() {
    let folder = tempdir().unwrap();
    let file = folder.path().join("screen.figcraft");
    write_screen(&file);
    let screen = DesignLayer::open(&file, "Screen").unwrap();
    let at = |x, y, width, height| Region {
        x,
        y,
        width,
        height,
    };
    for name in ["Button", "4"] {
        let region = screen.region_of(name, 200).unwrap();
        assert_eq!(region, at(40, 80, 80, 40), "twice as large");
    }
    let region = screen.region_of("Button", 33).unwrap();
    assert_eq!(region, at(6, 13, 14, 7), "parts of pixels are whole");

    let error = |name| screen.region_of(name, 200).unwrap_err().to_string();
    assert!(error("Btn").contains("Btn"));
    assert!(!at(0, 0, 40, 80).meets(&at(40, 80, 80, 40)));
    assert!(at(0, 0, 41, 81).meets(&at(40, 80, 80, 40)));
}

/// Runs `check-parity` on the screen: 0 passes, 1 fails, 2 is an error.
fn check(folder: &Path, capture: &RgbImage, more: &[&str]) -> Option<i32> {
    let path = |name: &str| -> PathBuf { folder.join(name) };
    capture.save(path("game.png")).unwrap();
    let status = Command::new(env!("CARGO_BIN_EXE_figcraft-bevy"))
        .arg("check-parity")
        .arg(path("game.png"))
        .arg("--design")
        .arg(path("screen.figcraft"))
        .args(["--layer", "Screen", "--tile", "20", "--max-bad-tiles", "0"])
        .arg("--out")
        .arg(path("sheet.webp"))
        .args(more)
        .status();
    status.unwrap().code()
}

#[test]
fn the_command_scores_the_ui_over_a_view() {
    if !is_installed() {
        return;
    }
    let folder = tempdir().unwrap();
    let file = folder.path().join("screen.figcraft");
    write_screen(&file);
    let screen = DesignLayer::open(&file, "Screen").unwrap();
    let mut game = played(&screen.draw(100, true).unwrap());
    let live = ["--ignore-root-paint", "--ignore-transparent"];
    let check = |game: &RgbImage, more: &[&str]| check(folder.path(), game, more);
    assert_eq!(check(&game, &[]), Some(1), "the root covers the view");
    assert_eq!(check(&game, &live), Some(0));
    let sheet = image::open(folder.path().join("sheet.webp")).unwrap();
    assert!(sheet.width() > 300 && sheet.height() > 200, "it shows all");

    let on_button = ["--ignore-root-paint", "--sublayer", "Button"];
    assert_eq!(check(&game, &on_button), Some(0), "its tiles are full");
    for (x, y) in (40..50).flat_map(|x| (45..55).map(move |y| (x, y))) {
        game.put_pixel(x, y, Rgb([255, 0, 0]));
    }
    assert_eq!(check(&game, &live), Some(1), "the button is broken");
    assert_eq!(check(&game, &on_button), Some(1));
    let no_layer = ["--sublayer", "Btn"];
    assert_eq!(check(&game, &no_layer), Some(2));
    let two_grounds = ["--ignore-transparent", "--background", "102030"];
    assert_eq!(check(&game, &two_grounds), Some(2));
}

/// An opaque screen with a round popup in a column that a stroke, a layer above and one below hold in place, all cut by
/// a mask.
fn write_popup(file: &Path) {
    let inside = |parent: u64, more: Value| {
        let mut all = json!({"parent": parent, "fills": solid()});
        common::merge(&mut all, more);
        all
    };
    let column = json!({
        "children": [6, 7, 8], "strokes": solid(), "stroke": {"weight": 6.0, "align": "inside"},
        "layout": {"mode": "vertical", "gap": 10.0, "padding": [5.0, 5.0, 5.0, 5.0]},
    });
    let popup = json!({
        "corners": radius(16.0), "children": [9],
        "fills": [{"type": "solid", "color": {"r": 0.9, "g": 0.8, "b": 0.6, "a": 1.0}}],
        "effects": [{
            "type": "dropShadow", "visible": true, "radius": 12.0, "spread": 0.0, "offset": [0.0, 6.0],
            "color": {"r": 0.0, "g": 0.0, "b": 0.0, "a": 0.6},
        }],
    });
    let screen = json!({"children": [3, 4, 5], "fills": solid()});
    let frame = |id, name, rect, more| layer(id, "frame", name, rect, more);
    let part = |id, name, rect, more| layer(id, "rectangle", name, rect, more);
    let layers = vec![
        frame(2, "Screen", [0.0, 0.0, 200.0, 240.0], screen),
        part(3, "Hud", [0.0, 0.0, 200.0, 40.0], inside(2, json!({}))),
        part(
            4,
            "Window",
            [0.0, 0.0, 200.0, 240.0],
            inside(2, json!({"is_mask": true})),
        ),
        frame(5, "Column", [20.0, 20.0, 160.0, 200.0], inside(2, column)),
        part(6, "Head", [11.0, 11.0, 100.0, 30.0], inside(5, json!({}))),
        frame(7, "Popup", [11.0, 51.0, 120.0, 90.0], inside(5, popup)),
        part(8, "Foot", [11.0, 151.0, 100.0, 30.0], inside(5, json!({}))),
        part(9, "Button", [20.0, 50.0, 80.0, 24.0], inside(7, json!({}))),
    ];
    fs::write(file, design(layers, &[])).unwrap();
}

/// The game that shows `ui` over the view, `right` pixels off its place.
fn played_by_bevy(ui: &RgbaImage, right: u32) -> RgbImage {
    RgbImage::from_fn(ui.width(), ui.height(), |x, y| {
        let pixel = x.checked_sub(right).map(|x| *ui.get_pixel(x, y));
        in_linear_light(pixel.unwrap_or(OPEN), view(x, y))
    })
}

#[test]
fn a_part_is_drawn_alone_where_it_stands() {
    if !is_installed() {
        return;
    }
    let folder = tempdir().unwrap();
    let file = folder.path().join("screen.figcraft");
    write_popup(&file);
    let screen = DesignLayer::open(&file, "Screen").unwrap();
    let whole = screen.draw(200, false).unwrap();
    let alone = screen.draw_alone("Popup", 200, false).unwrap();
    assert_eq!(alone.dimensions(), whole.dimensions());

    let is_full = |(_, _, pixel): &(u32, u32, &Rgba<u8>)| pixel.0[3] == 255;
    let full: Vec<_> = alone.enumerate_pixels().filter(is_full).collect();
    assert!(full.iter().all(|(x, y, it)| whole.get_pixel(*x, *y) == *it));
    let columns = full.iter().map(|(x, ..)| *x);
    let rows = full.iter().map(|(_, y, _)| *y);
    let place = [
        columns.clone().min(),
        columns.max(),
        rows.clone().min(),
        rows.max(),
    ];
    assert_eq!(place.map(Option::unwrap), [31, 150, 71, 160]);

    let alpha = |x, y| alone.get_pixel(x, y).0[3];
    for (x, y) in [(5, 5), (22, 30), (60, 40), (60, 200)] {
        assert_eq!(alpha(x, y), 0, "{x},{y} shows the rest of the screen");
    }
    assert!((1..255).contains(&alpha(90, 164)), "its shadow");
    assert!(screen.draw_alone("Popover", 200, false).is_err());
}

#[test]
fn a_popup_over_a_view_is_scored_alone() {
    if !is_installed() {
        return;
    }
    let folder = tempdir().unwrap();
    let file = folder.path().join("screen.figcraft");
    write_popup(&file);
    let screen = DesignLayer::open(&file, "Screen").unwrap();
    let popup = screen.draw_alone("Popup", 200, false).unwrap();
    let [game, moved] = [0, 2].map(|right| played_by_bevy(&popup, right));
    let check = |game: &RgbImage, more: &[&str]| check(folder.path(), game, more);

    let alone = ["--sublayer", "Popup", "--ignore-transparent"];
    assert_eq!(check(&game, &alone), Some(0));
    assert_eq!(check(&moved, &alone), Some(1), "2 pixels off");
    assert_eq!(check(&game, &alone[..2]), Some(1), "the view is a fault");
    assert_eq!(check(&game, &alone[2..]), Some(1), "the screen is opaque");
    let whole = flatten(&screen.draw(200, false).unwrap(), [0; 3]);
    assert_eq!(check(&whole, &alone[..2]), Some(0));

    let region = screen.region_of("Popup", 200).unwrap();
    let design = over_linear_game(&popup, &moved).unwrap();
    let parity = compare_where(&design, &moved, 20, |tile| region.meets(tile)).unwrap();
    let edge = "31,95,2,40".parse().unwrap();
    let mut bad = parity.bad_tiles(0.95).into_iter();
    assert!(bad.any(|tile| tile.region.meets(&edge)), "its left edge");
}
