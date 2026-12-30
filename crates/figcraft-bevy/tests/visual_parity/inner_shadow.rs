//! Shadows in boxes, on the GPU and against FigCraft itself.

use std::fs::{self, File};
use std::io::Write;
use std::process::{Command, Stdio};

use bevy::asset::RenderAssetUsages;
use bevy::image::{CompressedImageFormats, ImageFormat, ImageSampler, ImageType};
use bevy::prelude::*;
use figcraft_bevy::schema::*;
use figcraft_bevy_cli::archive::FigCraftArchive;
use figcraft_bevy_cli::assets::Assets as Pictures;
use figcraft_bevy_cli::convert::Converter;
use figcraft_bevy_cli::mcp::{FigCraftMcpClient, figcraft_cli};
use serde_json::{Value, json};
use tempfile::tempdir;
use zip::ZipWriter;
use zip::write::SimpleFileOptions;

use super::common::{RED, component, frame, image, solid};
use super::stroke::depth;
use super::{BLUE, GOLD, GREEN, GROUND, PLUM, draw, draw_at, filled, gold};

const RED_PIXEL: [u8; 4] = [255, 0, 0, 255];
const GREEN_PIXEL: [u8; 4] = [0, 255, 0, 255];
const CARD: [f32; 4] = [20.0, 20.0, 100.0, 80.0];
const SIDES: [u32; 2] = [140, 120];

/// A sharp one that reaches `spread` into the box from every side.
fn rim(spread: f32, color_srgb: [f32; 4]) -> InnerShadowSpec {
    InnerShadowSpec {
        offset: [0.0; 2],
        blur: 0.0,
        spread,
        color_srgb,
    }
}

fn card(fills: Vec<FillSpec>, inner_shadows: Vec<InnerShadowSpec>) -> UiNode {
    let mut card = frame("Card", CARD);
    card.radii = CornerRadii::all(24.0);
    card.fills = fills;
    card.inner_shadows = inner_shadows;
    card
}

fn on_sheet(node: UiNode) -> UiTree {
    let [width, height] = SIDES.map(|side| side as f32);
    let mut sheet = frame("Sheet", [0.0, 0.0, width, height]);
    sheet.children = vec![node];
    component(sheet)
}

fn pixels([width, height]: [u32; 2]) -> impl Iterator<Item = [u32; 2]> {
    (0..height).flat_map(move |y| (0..width).map(move |x| [x, y]))
}

/// The later one lies on top. Under a stroke, over a fill of any kind, and in a box without one.
#[test]
fn shadows_lie_between_the_fills_and_the_stroke_and_stay_in_the_box() {
    let stops = [0.0, 1.0].map(|position| GradientStop {
        position,
        srgb: GREEN,
    });
    let gradient = FillSpec::LinearGradient {
        from: [0.5, 0.0],
        to: [0.5, 1.0],
        stops: stops.into(),
    };
    for (name, fills, inside) in [
        ("a colour", vec![solid(GREEN)], GREEN_PIXEL),
        ("a gradient", vec![gradient], GREEN_PIXEL),
        ("a picture", vec![image("gold.png", default())], GOLD),
        ("nothing", Vec::new(), GROUND),
    ] {
        for weight in [0.0, 4.0] {
            let mut card = card(fills.clone(), vec![rim(16.0, RED), rim(10.0, BLUE)]);
            card.stroke = (weight > 0.0)
                .then(|| StrokeSpec::solid(weight, StrokeAlign::Inside, [1.0, 1.0, 1.0, 1.0]));
            card.children = vec![filled("Leaf", [0.0, 36.0, 30.0, 8.0], PLUM)];
            let pixel = draw(on_sheet(card), 1.0, vec![("gold.png", gold())]);
            for [x, y] in pixels(SIDES) {
                let wanted = match depth([x, y], CARD, 24.0) {
                    _ if (20..50).contains(&x) && (56..64).contains(&y) => [42, 33, 64, 255],
                    depth if depth < -1.0 => GROUND,
                    depth if depth > 1.0 && depth < weight - 1.0 => [255; 4],
                    depth if depth > weight + 1.0 && depth < 9.0 => [0, 0, 255, 255],
                    depth if depth > 11.0 && depth < 15.0 => RED_PIXEL,
                    depth if depth > 17.0 => inside,
                    _ => continue,
                };
                assert_eq!(pixel(x, y), wanted, "{name}, stroke {weight}, at {x}, {y}");
            }
        }
    }
}

#[test]
fn a_round_box_cuts_the_shadows_in_it() {
    let mut inner = card(vec![solid(GREEN)], vec![rim(12.0, RED)]);
    inner.layout = frame("Card", [0.0, 0.0, CARD[2], CARD[3]]).layout;
    inner.radii = CornerRadii::default();
    let mut window = frame("Window", CARD);
    window.radii = CornerRadii::all(40.0);
    window.clip_children = true;
    window.children = vec![inner];
    let pixel = draw(on_sheet(window), 1.0, Vec::new());
    for [x, y] in pixels(SIDES) {
        let [in_window, in_card] = [40.0, 0.0].map(|radius| depth([x, y], CARD, radius));
        if in_window < -1.0 {
            assert_eq!(pixel(x, y), GROUND, "{x}, {y}");
        } else if in_window > 1.0 {
            let wanted = if in_card < 12.0 {
                RED_PIXEL
            } else {
                GREEN_PIXEL
            };
            assert_eq!(pixel(x, y), wanted, "{x}, {y}");
        }
    }
}

/// A box that the design fades does so as one picture, and a tree that the game fades comes back.
#[test]
fn a_shadow_fades_with_its_box() {
    let faded = |own: f32, of_tree: f32| {
        let mut card = card(vec![solid(GREEN)], vec![rim(12.0, RED)]);
        card.opacity = own;
        draw_at(on_sheet(card), 1.0, Vec::new(), of_tree)
    };
    let (whole, own, gone) = (faded(1.0, 1.0), faded(0.5, 1.0), faded(1.0, 0.0));
    assert_eq!(whole(70, 25), RED_PIXEL);
    let [red, green, blue, _] = own(70, 25);
    assert!(red > 100 && blue > 100, "{red}, {blue}: half of each");
    assert_eq!(green, 0, "the fill under the shadow shows through");
    let [red, ..] = faded(1.0, 0.5)(70, 25);
    assert!((100..220).contains(&red), "{red} in a tree that fades");
    for [x, y] in pixels(SIDES) {
        assert_eq!(gone(x, y), GROUND, "{x}, {y}");
    }
}

fn is_installed() -> bool {
    let mut probe = Command::new(figcraft_cli());
    let probe = probe.arg("--version").stdout(Stdio::null()).status();
    let is_installed = probe.is_ok_and(|status| status.success());
    if !is_installed {
        eprintln!("skipped: figcraft-cli is not installed");
    }
    is_installed
}

fn srgb(hex: u32, alpha: f32) -> Value {
    let [_, r, g, b] = hex.to_be_bytes().map(|c| f32::from(c) / 255.0);
    json!({"r": r, "g": g, "b": b, "a": alpha})
}

fn plain(hex: u32) -> Value {
    json!([{"type": "solid", "color": srgb(hex, 1.0), "opacity": 1.0, "visible": true}])
}

fn inner(hex: u32, alpha: f32, offset: [f32; 2], radius: f32, spread: f32) -> Value {
    json!({
        "type": "innerShadow", "color": srgb(hex, alpha), "offset": offset, "radius": radius,
        "spread": spread, "visible": true,
    })
}

struct Clay {
    name: &'static str,
    size: [f32; 2],
    radii: [f32; 4],
    fills: Value,
    effects: Value,
}

/// The parts of a kit without strokes: a light from the top and a dark roll at the bottom.
fn clay() -> Vec<Clay> {
    let gradient = |top: u32, bottom: u32| {
        json!([{
            "type": "gradient", "kind": "linear", "from": [0.5, 0.0], "to": [0.5, 1.0], "width": [1.0, 0.0],
            "stops": [
                {"position": 0.0, "color": srgb(top, 1.0)},
                {"position": 1.0, "color": srgb(bottom, 1.0)},
            ],
            "opacity": 1.0, "visible": true,
        }])
    };
    vec![
        Clay {
            name: "Pillow",
            size: [240.0, 112.0],
            radii: [36.0; 4],
            fills: plain(0xD9784A),
            effects: json!([
                inner(0x8A3A1E, 0.55, [0.0, -10.0], 16.0, 0.0),
                inner(0xFFE3C4, 0.7, [0.0, 6.0], 10.0, 0.0),
            ]),
        },
        Clay {
            name: "Slab",
            size: [240.0, 112.0],
            radii: [28.0; 4],
            fills: gradient(0xEE6A55, 0xB93B30),
            effects: json!([
                inner(0x5E1410, 0.6, [0.0, -8.0], 14.0, 2.0),
                inner(0xFFD2C0, 0.8, [0.0, 5.0], 6.0, -1.0),
            ]),
        },
        Clay {
            name: "Well",
            size: [240.0, 112.0],
            radii: [24.0; 4],
            fills: plain(0xFBF1DC),
            effects: json!([inner(0x8C6239, 0.35, [0.0, 6.0], 12.0, 0.0)]),
        },
        Clay {
            name: "Pill",
            size: [240.0, 64.0],
            radii: [32.0; 4],
            fills: plain(0x3B3654),
            effects: json!([
                inner(0x000000, 0.5, [0.0, -6.0], 10.0, 0.0),
                inner(0xFFFFFF, 0.25, [0.0, 4.0], 6.0, 0.0),
            ]),
        },
        Clay {
            name: "Tab",
            size: [240.0, 112.0],
            radii: [56.0, 12.0, 0.0, 30.0],
            fills: plain(0xF4D9A8),
            effects: json!([inner(0x7A4B20, 0.6, [6.0, -9.0], 12.0, 4.0)]),
        },
        Clay {
            name: "Edge",
            size: [240.0, 112.0],
            radii: [20.0; 4],
            fills: plain(0xFFFFFF),
            effects: json!([
                inner(0xC04030, 1.0, [0.0, 14.0], 0.0, -4.0),
                inner(0x3050C0, 0.5, [10.0, 0.0], 0.0, 6.0),
            ]),
        },
    ]
}

/// Of a tile of the sheet.
const TILE: [f32; 2] = [280.0, 152.0];
const SHEET: u64 = 2;

/// A tile for each of `parts` under each other.
fn design(parts: &[Clay]) -> Vec<u8> {
    let layer = |id: u64, parent: u64, name: &str, [x, y]: [f32; 2], [width, height]: [f32; 2]| {
        json!({
            "id": id, "parent": parent, "type": "frame", "name": name, "width": width, "height": height,
            "transform": [1.0, 0.0, 0.0, 1.0, x, y],
        })
    };
    let ids: Vec<u64> = (SHEET + 1..).take(parts.len()).collect();
    let size = [TILE[0], TILE[1] * parts.len() as f32];
    let mut sheet = layer(SHEET, 1, "Sheet", [0.0; 2], size);
    sheet["fills"] = plain(0x6FA04B);
    sheet["children"] = json!(ids);
    let page = json!({
        "id": 1, "type": "page", "name": "Page", "children": [SHEET], "width": 0.0, "height": 0.0,
    });
    let mut nodes = json!({"1": page, "2": sheet});
    for ((id, part), at) in ids.iter().zip(parts).zip(0u8..) {
        let corner = [20.0, 20.0 + TILE[1] * f32::from(at)];
        let mut box_of = layer(*id, SHEET, part.name, corner, part.size);
        box_of["corners"] = json!({"radii": part.radii, "smoothing": 0.0});
        box_of["fills"] = part.fills.clone();
        box_of["effects"] = part.effects.clone();
        nodes[id.to_string()] = box_of;
    }
    let document = json!({
        "format": "figcraft", "version": 1, "name": "clay", "pages": [1], "current_page": 1, "nodes": nodes,
        "next_id": 100, "styles": [], "variables": {"collections": [], "variables": []}, "imageIndex": [],
    });
    document.to_string().into_bytes()
}

/// The pixels of a design in FigCraft and, from its export, in Bevy.
#[test]
fn clay_looks_as_figcraft_draws_it() {
    if !is_installed() {
        return;
    }
    let parts = clay();
    let folder = tempdir().expect("a folder");
    let file = folder.path().join("clay.figcraft");
    let mut zip = ZipWriter::new(File::create(&file).expect("a file"));
    let started = zip.start_file("document.json", SimpleFileOptions::default());
    started.expect("a file in the archive");
    zip.write_all(&design(&parts)).expect("room for it");
    zip.finish().expect("an archive");

    let bytes = fs::read(&file).expect("the file");
    let archive = FigCraftArchive::from_bytes(bytes).expect("a design");
    let mut converter = Converter::new(&archive, Pictures::new("img/".into()));
    let tree = converter.tree(SHEET, UiTreeKind::Component);
    let tree = tree.expect("a sheet").expect("a tree");
    assert!(converter.notes.is_empty(), "lost: {}", converter.notes);

    for scale in [1.0, 2.0] {
        let mut engine = FigCraftMcpClient::open_file(&file).expect("an engine");
        let png = engine.export_png(&[SHEET], scale).expect("a picture");
        let png = Image::from_buffer(
            &png,
            ImageType::Format(ImageFormat::Png),
            CompressedImageFormats::NONE,
            true,
            ImageSampler::Default,
            RenderAssetUsages::default(),
        );
        let design = png.expect("a picture");
        let pixel = draw(tree.clone(), scale, Vec::new());
        for (part, at) in parts.iter().zip(0u8..) {
            assert_alike(part, f32::from(at), scale, &design, &pixel);
        }
    }
}

/// The edge of a box may differ: Bevy blends it with the ground in linear light.
fn assert_alike(
    part: &Clay,
    at: f32,
    scale: f32,
    design: &Image,
    pixel: &impl Fn(u32, u32) -> [u8; 4],
) {
    let [width, height] = part.size.map(|side| side * scale);
    let [left, top] = [20.0, 20.0 + TILE[1] * at].map(|side| side * scale);
    let [mut worst, mut total, mut count] = [0.0_f32; 3];
    for [x, y] in pixels([width as u32, height as u32]) {
        let largest = part.radii.into_iter().fold(0.0, f32::max) * scale;
        let is_edge = depth([x, y], [0.0, 0.0, width, height], largest) < 1.5;
        if is_edge {
            continue;
        }
        let [x, y] = [x + left as u32, y + top as u32];
        let wanted = design.get_color_at(x, y).expect("a pixel of the design");
        let wanted = wanted.to_srgba().to_u8_array();
        for (is, wanted) in pixel(x, y).into_iter().zip(wanted).take(3) {
            let miss = f32::from(is.abs_diff(wanted));
            worst = worst.max(miss);
            total += miss;
            count += 1.0;
        }
    }
    let mean = total / count;
    assert!(count > 10_000.0, "{}: only {count} values", part.name);
    // The two smooth the edge of a sharp shadow in ways of their own.
    let most = if part.name == "Edge" { 48.0 } else { 5.0 };
    assert!(
        worst <= most && mean < 0.3,
        "{} at {scale}: {worst} of 255 at worst, {mean} on average",
        part.name
    );
}
