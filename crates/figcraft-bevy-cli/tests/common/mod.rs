//! Builds small `.figcraft` files in memory.
#![allow(dead_code, reason = "every test file uses its own part")]

use std::io::{Cursor, Write};
use std::process::{Command, Stdio};

use figcraft_bevy_cli::archive::FigCraftArchive;
use figcraft_bevy_cli::mcp::figcraft_cli;
use figcraft_bevy_schema::{linear_to_srgb, srgb_to_linear};
use image::{ImageFormat, Rgb, Rgba, RgbaImage};
use serde_json::{Map, Value, json};
use sha2::{Digest, Sha256};
use zip::ZipWriter;
use zip::write::SimpleFileOptions;

pub const PAGE: u64 = 1;

/// Whether `figcraft-cli` is here. Says so when a test is skipped without it.
pub fn is_installed() -> bool {
    let probe = Command::new(figcraft_cli())
        .arg("--version")
        .stdout(Stdio::null())
        .stderr(Stdio::null())
        .status();
    let is_installed = probe.is_ok_and(|status| status.success());
    if !is_installed {
        eprintln!("skipped: figcraft-cli is not installed");
    }
    is_installed
}

pub struct Picture {
    pub hash: String,
    pub png: Vec<u8>,
    size: (u32, u32),
}

pub fn picture(pixels: &RgbaImage) -> Picture {
    let mut png = Cursor::new(Vec::new());
    pixels.write_to(&mut png, ImageFormat::Png).unwrap();
    let png = png.into_inner();
    let hash = Sha256::digest(&png)
        .iter()
        .map(|byte| format!("{byte:02x}"))
        .collect();
    Picture {
        hash,
        png,
        size: pixels.dimensions(),
    }
}

/// One page with these layers. A layer without a `parent` stands on the page.
pub fn design(layers: Vec<Value>, pictures: &[&Picture]) -> Vec<u8> {
    let mut nodes = Map::new();
    let mut on_page = Vec::new();
    for mut layer in layers {
        if layer.get("parent").is_none() {
            layer["parent"] = json!(PAGE);
            on_page.push(layer["id"].clone());
        }
        nodes.insert(layer["id"].to_string(), layer);
    }
    let page = json!({"id": PAGE, "name": "Page", "type": "page", "children": on_page, "width": 0.0, "height": 0.0});
    nodes.insert(PAGE.to_string(), page);
    let index = |p: &&Picture| json!({"hash": p.hash, "width": p.size.0, "height": p.size.1});
    let document = json!({
        "format": "figcraft", "version": 1, "name": "fixture", "pages": [PAGE], "nodes": nodes, "current_page": PAGE,
        "next_id": 100_000, "styles": [], "variables": {"collections": [], "variables": []},
        "imageIndex": pictures.iter().map(index).collect::<Vec<_>>(),
    });
    zip_of(&document, pictures)
}

pub fn zip_of(document: &Value, pictures: &[&Picture]) -> Vec<u8> {
    let mut zip = ZipWriter::new(Cursor::new(Vec::new()));
    zip.start_file("document.json", SimpleFileOptions::default())
        .unwrap();
    zip.write_all(document.to_string().as_bytes()).unwrap();
    for picture in pictures {
        zip.start_file(
            format!("images/{}", picture.hash),
            SimpleFileOptions::default(),
        )
        .unwrap();
        zip.write_all(&picture.png).unwrap();
    }
    zip.finish().unwrap().into_inner()
}

pub fn open(layers: Vec<Value>, pictures: &[&Picture]) -> FigCraftArchive {
    FigCraftArchive::from_bytes(design(layers, pictures)).unwrap()
}

/// A layer at `[x, y, width, height]` in its parent, with more keys on top.
pub fn layer(
    id: u64,
    kind: &str,
    name: &str,
    [x, y, width, height]: [f64; 4],
    more: Value,
) -> Value {
    let mut layer = json!({
        "id": id, "type": kind, "name": name, "transform": [1.0, 0.0, 0.0, 1.0, x, y], "width": width, "height": height,
    });
    merge(&mut layer, more);
    layer
}

pub fn merge(layer: &mut Value, more: Value) {
    let (Value::Object(layer), Value::Object(more)) = (layer, more) else {
        panic!("a layer is an object");
    };
    layer.extend(more);
}

pub fn solid() -> Value {
    json!([{"type": "solid", "color": {"r": 0.2, "g": 0.4, "b": 0.6, "a": 1.0}, "opacity": 1.0, "visible": true}])
}

pub fn radius(radius: f64) -> Value {
    json!({"radii": vec![radius; 4], "smoothing": 0.0})
}

pub fn image_fill(picture: &Picture, crop: Value, filters: Value) -> Value {
    let mut all = json!({
        "exposure": 0.0, "contrast": 0.0, "saturation": 0.0, "temperature": 0.0, "tint": 0.0, "highlights": 0.0,
        "shadows": 0.0,
    });
    merge(&mut all, filters);
    let scale_mode = if crop.is_null() { "fill" } else { "crop" };
    json!([{
        "type": "image", "image": picture.hash, "scale_mode": scale_mode, "scale": 1.0, "rotation": 0, "crop": crop,
        "filters": all, "opacity": 1.0, "visible": true, "blend": "normal",
    }])
}

/// A pixel of the UI over `ground`, mixed in linear light as Bevy does.
pub fn in_linear_light(ui: Rgba<u8>, ground: [u8; 3]) -> Rgb<u8> {
    let [ink @ .., alpha] = ui.0;
    let part = f32::from(alpha) / 255.0;
    let light = |it: u8| srgb_to_linear(f32::from(it) / 255.0);
    Rgb(std::array::from_fn(|i| {
        let mixed = light(ink[i]) * part + light(ground[i]) * (1.0 - part);
        (linear_to_srgb(mixed) * 255.0).round() as u8
    }))
}

/// A box with round corners on a transparent ground, one colour in a frame of another.
pub fn plate_pixels(side: u32, corner: f64, frame: u32) -> RgbaImage {
    RgbaImage::from_fn(side, side, |x, y| {
        if !in_rounded(x, y, 0, side, corner) {
            return Rgba([0, 0, 0, 0]);
        }
        let is_window = in_rounded(x, y, frame, side - frame, corner - f64::from(frame));
        if is_window {
            Rgba([240, 220, 180, 255])
        } else {
            Rgba([60, 40, 30, 255])
        }
    })
}

fn in_rounded(x: u32, y: u32, from: u32, to: u32, corner: f64) -> bool {
    if x < from || y < from || x >= to || y >= to {
        return false;
    }
    let inside = |v: u32| (f64::from(v - from) + 0.5).min(f64::from(to - v) - 0.5);
    let (dx, dy) = (inside(x), inside(y));
    dx >= corner || dy >= corner || (corner - dx).hypot(corner - dy) <= corner
}

/// The nine slices of a square picture with equal corners, as FigCraft cuts them. The middle is drawn `stretch` wide.
pub fn slices(
    first_id: u64,
    parent: u64,
    picture: &Picture,
    corner: f64,
    stretch: f64,
) -> Vec<Value> {
    let side = f64::from(picture.size.0);
    let cuts = [
        (0.0, corner, 0.0, corner),
        (corner, side - 2.0 * corner, corner, stretch),
        (side - corner, corner, corner + stretch, corner),
    ];
    let mut slices = Vec::new();
    for (row, (v, part_v, y, height)) in cuts.into_iter().enumerate() {
        for (column, (u, part_u, x, width)) in cuts.into_iter().enumerate() {
            let crop = json!([part_u / side, 0.0, 0.0, part_v / side, u / side, v / side]);
            let more = json!({"parent": parent, "fills": image_fill(picture, crop, json!({}))});
            let id = first_id + slices.len() as u64;
            slices.push(layer(
                id,
                "rectangle",
                &format!("slice_{row}_{column}"),
                [x, y, width, height],
                more,
            ));
        }
    }
    slices
}
