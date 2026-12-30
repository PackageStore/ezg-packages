//! Holds the native reader against FigCraft itself. Skipped where `figcraft-cli` is not installed.

mod common;

use std::fs;

use common::{design, image_fill, is_installed, layer, open, picture, solid};
use figcraft_bevy_cli::archive::FigCraftArchive;
use figcraft_bevy_cli::export::{Options, export};
use figcraft_bevy_cli::images::{ImageRef, PictureStore};
use figcraft_bevy_cli::mcp::FigCraftMcpClient;
use figcraft_bevy_schema::DESIGN_FRAME;
use image::{Rgba, RgbaImage};
use serde_json::{Value, json};
use tempfile::tempdir;

const ART: u64 = 3;
const TURNED: u64 = 4;
const INSTANCE: u64 = 5;

fn fixture() -> Vec<u8> {
    let colours = RgbaImage::from_fn(16, 16, |x, y| Rgba([x as u8 * 17, y as u8 * 17, 90, 255]));
    let art = picture(&colours);
    let warm = json!({"exposure": 0.3, "contrast": 0.4, "saturation": -0.5, "shadows": 0.2});
    let fills = image_fill(&art, Value::Null, warm);
    let turned = json!({"fills": solid(), "transform": [0.6, 0.8, -0.8, 0.6, 300.0, 40.0]});
    let layers = vec![
        layer(
            2,
            "component",
            "Card",
            [100.0, 50.0, 400.0, 300.0],
            json!({"children": [ART, TURNED]}),
        ),
        merged(layer(
            ART,
            "rectangle",
            "Art",
            [10.0, 20.0, 16.0, 16.0],
            json!({"fills": fills}),
        )),
        merged(layer(
            TURNED,
            "rectangle",
            "Turned",
            [0.0, 0.0, 50.0, 30.0],
            turned,
        )),
        json!({
            "id": INSTANCE, "mirror": true, "source": 2, "name": "Copy", "children": [6, 7], "overrides": ["name"],
            "kind": {"type": "instance", "component": 2, "props": {}}, "transform": [1.0, 0.0, 0.0, 1.0, 700.0, 50.0],
        }),
        json!({"id": 6, "mirror": true, "source": ART, "parent": INSTANCE}),
        json!({"id": 7, "mirror": true, "source": TURNED, "parent": INSTANCE}),
    ];
    design(layers, &[&art])
}

fn merged(mut child: Value) -> Value {
    child["parent"] = json!(2);
    child
}

#[test]
fn layers_and_baked_pixels_match_the_engine() {
    if !is_installed() {
        return;
    }
    let folder = tempdir().unwrap();
    let file = folder.path().join("fixture.figcraft");
    fs::write(&file, fixture()).unwrap();
    let mut engine = FigCraftMcpClient::open_file(&file).unwrap();
    let archive = FigCraftArchive::open(&file).unwrap();

    let tree = engine
        .inspect_document(&["name", "type", "absoluteBounds"])
        .unwrap();
    assert_eq!(tree["pages"][0]["children"].as_array().unwrap().len(), 2);
    for id in [2, ART, TURNED, INSTANCE, 6, 7] {
        let theirs = engine.get_node(id, 0).unwrap();
        let ours = archive.document.layer_tree(id).unwrap();
        assert_eq!(theirs["name"], ours.node.name());
        assert_eq!(
            theirs["type"].as_str().unwrap().to_lowercase(),
            ours.node.type_name()
        );
        let side = |key: &str| theirs["absoluteBounds"][key].as_f64().unwrap();
        let bounds = [
            ours.bounds.left,
            ours.bounds.top,
            ours.bounds.width(),
            ours.bounds.height(),
        ];
        for (ours, theirs) in
            bounds
                .into_iter()
                .zip([side("x"), side("y"), side("width"), side("height")])
        {
            assert!(
                (ours - theirs).abs() < 0.01,
                "layer {id}: {ours} is not {theirs}"
            );
        }
    }

    let theirs = image::load_from_memory(&engine.export_png(&[ART], 1.0).unwrap())
        .unwrap()
        .into_rgba8();
    let art = archive.document.resolve(ART).unwrap();
    let ours = PictureStore::new(&archive)
        .baked(&ImageRef::of(art.image_fill().unwrap()).unwrap())
        .unwrap();
    assert_eq!(ours.dimensions(), theirs.dimensions());
    let worst = ours
        .as_raw()
        .iter()
        .zip(theirs.as_raw())
        .map(|(a, b)| a.abs_diff(*b))
        .max();
    assert!(worst <= Some(1), "a channel is off by {worst:?}");
}

#[test]
fn an_unknown_layer_is_an_error() {
    if !is_installed() {
        return;
    }
    let folder = tempdir().unwrap();
    let file = folder.path().join("fixture.figcraft");
    fs::write(&file, fixture()).unwrap();
    let error = FigCraftMcpClient::open_file(&file)
        .unwrap()
        .get_node(999, 0)
        .unwrap_err();
    assert!(error.to_string().contains("999"), "{error}");
}

#[test]
fn an_open_document_reads_like_its_file() {
    if !is_installed() {
        return;
    }
    let folder = tempdir().unwrap();
    let file = folder.path().join("fixture.figcraft");
    fs::write(&file, fixture()).unwrap();
    let bytes = FigCraftMcpClient::open_file(&file)
        .unwrap()
        .archive_bytes()
        .unwrap();
    let live = FigCraftArchive::from_bytes(bytes).unwrap().document;
    let saved = FigCraftArchive::open(&file).unwrap().document;
    assert_eq!(live.nodes.len(), saved.nodes.len());
    for id in saved.nodes.keys() {
        let [live, saved] = [&live, &saved].map(|document| document.resolve(*id).unwrap());
        assert_eq!((live.name(), live.size()), (saved.name(), saved.size()));
    }
}

/// An oval, and a filled half of a circle whose outline stands out of its box.
#[test]
fn shapes_are_drawn_in_white_or_with_their_strokes() {
    if !is_installed() {
        return;
    }
    let stroke = json!({"weight": 4.0, "align": "outside"});
    let oval = json!({"parent": 2, "fills": solid()});
    let half = json!({
        "parent": 2, "fills": solid(), "strokes": solid(), "stroke": stroke, "start": 0.0, "sweep": std::f64::consts::PI,
    });
    let layers = vec![
        layer(
            2,
            "frame",
            "Screen",
            [0.0, 0.0, 1080.0, 2400.0],
            json!({"children": [3, 4]}),
        ),
        layer(3, "ellipse", "Oval", [0.0, 0.0, 40.0, 20.0], oval),
        layer(4, "ellipse", "Half", [50.0, 0.0, 40.0, 40.0], half),
    ];
    let out = tempdir().unwrap();
    let options = Options {
        out_layout: out.path().into(),
        out_assets: out.path().into(),
        frame: DESIGN_FRAME,
        screens: Vec::new(),
        components: false,
        exclude_layers: Vec::new(),
        force: false,
    };
    let exported = export(&open(layers, &[]), "shapes.figcraft", &options).unwrap();
    assert_eq!(exported.images_written, 2);
    let mut drawn: Vec<RgbaImage> = fs::read_dir(out.path())
        .unwrap()
        .map(|entry| entry.unwrap().path())
        .filter(|path| path.extension().is_some_and(|kind| kind == "png"))
        .map(|path| image::open(path).unwrap().into_rgba8())
        .collect();
    drawn.sort_by_key(RgbaImage::width);
    let [oval, half] = drawn.as_slice() else {
        panic!("two pictures");
    };
    assert_eq!(oval.dimensions(), (80, 40));
    assert_eq!(oval.get_pixel(40, 20), &Rgba([255; 4]), "in its middle");
    assert_eq!(oval.get_pixel(2, 2)[3], 0, "beyond its edge");
    assert_eq!(half.dimensions(), (96, 96), "4 units more on every side");
    assert_eq!(half.get_pixel(48, 60), &Rgba([51, 102, 153, 255]));
    assert_eq!(half.get_pixel(48, 20)[3], 0, "the half that is not there");
    assert_eq!(half.get_pixel(48, 91)[3], 255, "its outline");
}
