//! Layers of small designs as the trees the runtime reads.

mod common;

use common::{image_fill, layer, merge, open, picture, plate_pixels, slices, solid};
use figcraft_bevy_cli::archive::FigCraftArchive;
use figcraft_bevy_cli::assets::Assets;
use figcraft_bevy_cli::convert::Converter;
use figcraft_bevy_schema::{
    AxisSizing, BoxShadowSpec, Edges, FillSpec, FlexDir, InnerShadowSpec, LayoutSpec, MainAlign,
    SizeLimits, UiNode, UiNodeKind, UiTree, UiTreeKind,
};
use image::{Rgba, RgbaImage};
use serde_json::{Value, json};

const SCREEN: u64 = 2;

fn converter(archive: &FigCraftArchive) -> Converter<'_> {
    Converter::new(archive, Assets::new("../img/".into()))
}

fn tree(archive: &FigCraftArchive) -> UiTree {
    let tree = converter(archive).tree(SCREEN, UiTreeKind::Screen);
    tree.unwrap().unwrap()
}

/// A screen with these layers, given without a parent.
fn screen(layers: Vec<Value>) -> Vec<Value> {
    let ids: Vec<_> = layers.iter().map(|layer| layer["id"].clone()).collect();
    let mut all = vec![layer(
        SCREEN,
        "frame",
        "Screen",
        [500.0, 90.0, 1080.0, 2400.0],
        json!({"children": ids}),
    )];
    all.extend(layers.into_iter().map(|layer| inside(SCREEN, layer)));
    all
}

fn inside(parent: u64, mut layer: Value) -> Value {
    layer["parent"] = json!(parent);
    layer
}

fn names(node: &UiNode) -> Vec<&str> {
    node.children.iter().map(|it| it.name.as_str()).collect()
}

#[test]
fn an_auto_layout_says_how_its_children_size_themselves() {
    let row = json!({
        "children": [11, 12, 13],
        "layout": {"mode": "horizontal", "gap": 8.0, "padding": [1.0, 2.0, 3.0, 4.0], "main_align": "spaceBetween",
            "strokes_included": false},
    });
    let part = |id, name, child_layout| {
        let more = json!({"parent": 10, "child_layout": child_layout});
        layer(id, "frame", name, [4.0, 1.0, 50.0, 30.0], more)
    };
    let mut layers = screen(vec![layer(
        10,
        "frame",
        "Row",
        [0.0, 0.0, 300.0, 34.0],
        row,
    )]);
    layers.extend([
        part(11, "Fixed", Value::Null),
        part(
            12,
            "Fill",
            json!({"sizing_h": "fill", "sizing_v": "hug", "max_w": 90.0}),
        ),
        part(13, "Free", json!({"absolute": true})),
    ]);
    let tree = tree(&open(layers, &[]));
    let row = &tree.root.children[0];
    let LayoutSpec::Flex {
        direction,
        gap,
        padding,
        strokes_included,
        main_align,
        ..
    } = row.layout
    else {
        panic!("{:?} is no auto layout", row.layout);
    };
    assert_eq!(
        (direction, gap, main_align),
        (FlexDir::Row, 8.0, MainAlign::SpaceBetween)
    );
    assert_eq!(padding, Edges::from([1.0, 2.0, 3.0, 4.0]));
    assert!(!strokes_included);
    let limits = SizeLimits {
        max_width: Some(90.0),
        ..SizeLimits::default()
    };
    assert_eq!(row.children[1].layout.limits(), limits);
    let sizing = |node: &UiNode| match node.layout {
        LayoutSpec::FlowItem {
            width_sizing,
            height_sizing,
            ..
        } => Some((width_sizing, height_sizing)),
        _ => None,
    };
    assert_eq!(
        row.children.iter().map(sizing).collect::<Vec<_>>(),
        [
            Some((AxisSizing::Fixed(50.0), AxisSizing::Fixed(30.0))),
            Some((AxisSizing::Fill, AxisSizing::Hug)),
            None
        ]
    );
}

#[test]
fn a_filtered_picture_points_to_its_baked_png() {
    let art = picture(&RgbaImage::from_pixel(4, 4, Rgba([90, 60, 30, 255])));
    let fills = image_fill(&art, Value::Null, json!({"exposure": -0.2}));
    let layers = screen(vec![layer(
        10,
        "rectangle",
        "Art",
        [0.0, 0.0, 40.0, 40.0],
        json!({"fills": fills}),
    )]);
    let archive = open(layers, &[&art]);
    let mut converter = converter(&archive);
    let tree = converter.tree(SCREEN, UiTreeKind::Screen).unwrap().unwrap();
    let node = &tree.root.children[0];
    let FillSpec::Image {
        asset_path,
        image_hash,
        filters,
        ..
    } = &node.fills[0]
    else {
        panic!("{:?} is no picture", node.fills);
    };
    assert_eq!(node.node_kind, UiNodeKind::Image);
    assert_eq!(asset_path, &format!("../img/{}_exp-20.png", art.hash));
    assert_eq!(image_hash, &art.hash);
    assert!(filters.is_identity(), "the PNG has them already");
    let entry = converter.assets.entries().next().unwrap();
    assert_eq!(entry.image.baked_filters.unwrap().exposure, -0.2);
}

#[test]
fn a_plate_is_one_picture_without_its_slices() {
    let art = picture(&plate_pixels(40, 12.0, 4));
    let children: Vec<u64> = (20..29).collect();
    let mut layers = screen(vec![layer(
        10,
        "frame",
        "Plate",
        [0.0, 0.0, 124.0, 124.0],
        json!({"children": children}),
    )]);
    layers.extend(slices(20, 10, &art, 14.0, 96.0));
    let tree = tree(&open(layers, &[&art]));
    let plate = &tree.root.children[0];
    assert_eq!(plate.node_kind, UiNodeKind::NineSlice);
    assert_eq!(names(plate), [""; 0]);
    let [
        FillSpec::NineSlice {
            asset_path, slice, ..
        },
    ] = plate.fills.as_slice()
    else {
        panic!("{:?} is no plate", plate.fills);
    };
    assert_eq!(asset_path, &format!("../img/{}.png", art.hash));
    assert_eq!((slice.border, slice.max_corner_scale), ([14.0; 4], 1.0));
}

#[test]
fn a_text_has_its_words_style_outline_and_shadow() {
    let label = json!({
        "characters": "READY",
        "style": {"font_family": "Baloo 2", "font_style": "Bold", "font_size": 34.0, "case": "upper"},
        "fills": solid(), "strokes": solid(), "stroke": {"weight": 6.0, "align": "center"},
        "effects": [{
            "type": "dropShadow", "color": {"r": 0.0, "g": 0.0, "b": 0.0, "a": 0.5}, "offset": [0.0, 4.0],
            "radius": 0.0, "visible": true,
        }],
    });
    let layers = screen(vec![layer(
        10,
        "text",
        "Label",
        [0.0, 0.0, 90.0, 40.0],
        label,
    )]);
    let tree = tree(&open(layers, &[]));
    let node = &tree.root.children[0];
    let text = node.text.as_ref().unwrap();
    assert_eq!(node.node_kind, UiNodeKind::Text);
    assert_eq!(
        (text.characters.as_str(), text.style.font_size),
        ("READY", 34.0)
    );
    assert_eq!(text.color_srgb, [0.2, 0.4, 0.6, 1.0]);
    assert_eq!(
        text.outline.unwrap().width_px,
        3.0,
        "the half outside of the letters"
    );
    assert_eq!(text.style.shadow.unwrap().offset, [0.0, 4.0]);
    assert!(
        node.fills.is_empty(),
        "the paint of a text is its colour, not a box"
    );
}

#[test]
fn a_turned_box_keeps_its_own_size_around_its_middle() {
    let mut turned = layer(
        10,
        "frame",
        "Ribbon",
        [0.0, 0.0, 60.0, 40.0],
        json!({"fills": solid()}),
    );
    turned["transform"] = json!([0.0, 2.0, -1.0, 0.0, 140.0, 240.0]);
    let tree = tree(&open(screen(vec![turned]), &[]));
    let node = &tree.root.children[0];
    let rect = node.layout.rect();
    assert_eq!(
        [rect.x, rect.y, rect.width, rect.height],
        [90.0, 280.0, 60.0, 40.0]
    );
    let transform = node.transform.unwrap();
    assert_eq!(transform.scale, [2.0, 1.0]);
    assert_eq!(transform.rotation, std::f32::consts::FRAC_PI_2);
    assert!(tree.root.transform.is_none(), "the place on the page");
}

#[test]
fn a_box_throws_its_shadow_and_an_empty_one_none() {
    let effects = json!([{
        "type": "dropShadow", "color": {"r": 0.0, "g": 0.0, "b": 0.0, "a": 0.5}, "offset": [0.0, 4.0],
        "radius": 16.0, "spread": 6.0, "visible": true,
    }]);
    let at = [0.0, 0.0, 60.0, 40.0];
    let card = json!({"fills": solid(), "effects": effects});
    let layers = screen(vec![
        layer(10, "frame", "Card", at, card),
        layer(11, "frame", "Empty", at, json!({"effects": effects})),
    ]);
    let archive = open(layers, &[]);
    let mut converter = converter(&archive);
    let tree = converter.tree(SCREEN, UiTreeKind::Screen).unwrap().unwrap();
    let wanted = BoxShadowSpec {
        offset: [0.0, 4.0],
        blur: 16.0,
        spread: 6.0,
        color_srgb: [0.0, 0.0, 0.0, 0.5],
        linear_veil_ink: true,
    };
    assert_eq!(tree.root.children[0].shadows, [wanted]);
    assert_eq!(tree.root.children[1].shadows, []);
    let notes = converter.notes.to_string();
    assert!(notes.contains("shadow or blur"), "{notes}");
    assert!(notes.contains("first Empty in Screen"), "{notes}");
}

/// The clay of a button: a warm light at the top over a dark roll at the bottom.
#[test]
fn a_box_keeps_the_shadows_in_it_whether_or_not_it_has_a_fill() {
    let shadow = |kind: &str, y: f64, more: Value| {
        let mut shadow = json!({
            "type": kind, "color": {"r": 1.0, "g": 0.9, "b": 0.8, "a": 0.5}, "offset": [0.0, y],
            "radius": 12.0, "spread": -2.0, "visible": true,
        });
        merge(&mut shadow, more);
        shadow
    };
    let effects = json!([
        shadow("innerShadow", -8.0, json!({})),
        shadow("dropShadow", 4.0, json!({})),
        shadow("innerShadow", 6.0, json!({})),
        shadow("innerShadow", 9.0, json!({"visible": false})),
    ]);
    let at = [0.0, 0.0, 60.0, 40.0];
    let button = json!({"fills": solid(), "effects": effects});
    let well = json!({"effects": [shadow("innerShadow", 6.0, json!({}))]});
    let blurred = json!([
        shadow("innerShadow", 6.0, json!({})),
        shadow("layerBlur", 0.0, json!({}))
    ]);
    let layers = |blurred: Value| {
        screen(vec![
            layer(10, "frame", "Button", at, button.clone()),
            layer(11, "ellipse", "Well", at, well.clone()),
            layer(12, "frame", "Blurred", at, json!({"effects": blurred})),
        ])
    };
    let archive = open(layers(json!([])), &[]);
    let mut sound = converter(&archive);
    let tree = sound.tree(SCREEN, UiTreeKind::Screen).unwrap().unwrap();
    let [button, well, _] = tree.root.children.as_slice() else {
        panic!("three boxes");
    };
    let wanted = [-8.0, 6.0].map(|y| InnerShadowSpec {
        offset: [0.0, y],
        blur: 12.0,
        spread: -2.0,
        color_srgb: [1.0, 0.9, 0.8, 0.5],
    });
    assert_eq!(button.inner_shadows, wanted, "bottom first");
    assert_eq!(button.shadows.len(), 1);
    assert_eq!(well.inner_shadows, wanted[1..]);
    assert_eq!(sound.notes.count("shadow or blur"), 0, "{}", sound.notes);

    let archive = open(layers(blurred), &[]);
    let mut lossy = converter(&archive);
    lossy.tree(SCREEN, UiTreeKind::Screen).unwrap();
    assert_eq!(lossy.notes.count("shadow or blur"), 1, "the blur");
}

#[test]
fn a_placeholder_is_left_out() {
    let placeholder = json!({"plugin_data": {"role": "placeholder-not-exported"}});
    let layers = screen(vec![
        layer(
            10,
            "frame",
            "Playfield",
            [0.0, 0.0, 1080.0, 900.0],
            placeholder,
        ),
        layer(11, "frame", "Hud", [0.0, 0.0, 1080.0, 90.0], json!({})),
    ]);
    assert_eq!(names(&tree(&open(layers, &[])).root), ["Hud"]);
}
