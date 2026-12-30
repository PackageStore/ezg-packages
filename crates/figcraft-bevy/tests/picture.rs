//! Pictures in their boxes, and the filters that run in the game.

mod common;

use bevy::asset::RenderAssetUsages;
use bevy::ecs::system::RunSystemOnce;
use bevy::math::Rect as Part;
use bevy::prelude::*;
use bevy::render::render_resource::{Extent3d, TextureDimension, TextureFormat};
use common::*;
use figcraft_bevy::schema::*;
use figcraft_bevy::{
    Filtered, SpawnedUi, UiImageFilter, UiImageFilterMaterial, UiPictures, UiTreeAsset,
};

const GREY: ImageFilterSpec = ImageFilterSpec {
    saturation: -1.0,
    exposure: 0.0,
    contrast: 0.0,
    temperature: 0.0,
    tint: 0.0,
    highlights: 0.0,
    shadows: 0.0,
};

fn texture(app: &mut App, [width, height]: [u32; 2]) -> Handle<Image> {
    let size = Extent3d {
        width,
        height,
        depth_or_array_layers: 1,
    };
    let texture = Image::new_fill(
        size,
        TextureDimension::D2,
        &[255; 4],
        TextureFormat::Rgba8UnormSrgb,
        RenderAssetUsages::default(),
    );
    app.world_mut().resource_mut::<Assets<Image>>().add(texture)
}

fn art(mode: ImageScaleMode, crop: Option<[f32; 6]>, filters: ImageFilterSpec) -> FillSpec {
    FillSpec::Image {
        asset_path: "a.png".into(),
        image_hash: "0".into(),
        scale_mode: mode,
        crop_transform: crop,
        tile_scale: 1.0,
        tint_srgb: None,
        filters,
    }
}

/// A picture of 200 × 100 in a box of 100 × 100.
fn show(
    mode: ImageScaleMode,
    crop: Option<[f32; 6]>,
    filters: ImageFilterSpec,
) -> (App, SpawnedUi) {
    let mut app = app(1080, 2400);
    let texture = texture(&mut app, [200, 100]);
    let mut node = frame("Picture", [0.0, 0.0, 100.0, 100.0]);
    node.fills = vec![art(mode, crop, filters)];
    let ui = spawn_with(&mut app, component(node), [("a.png", texture)]);
    (app, ui)
}

#[test]
fn a_filled_box_loses_the_sides() {
    let (app, ui) = show(ImageScaleMode::Fill, None, default());
    let part = get::<ImageNode>(&app, ui.root).rect;
    assert_eq!(part, Some(Part::new(50.0, 0.0, 150.0, 100.0)));
}

#[test]
fn a_fitted_picture_stands_whole_in_the_middle() {
    let (app, ui) = show(ImageScaleMode::Fit, None, default());
    let picture = get::<Children>(&app, ui.root)[0];
    assert_eq!(get::<ImageNode>(&app, picture).rect, None);
    assert_eq!(place(&app, picture), [0.0, 25.0, 100.0, 50.0]);
}

#[test]
fn a_crop_shows_its_part() {
    let crop = [0.5, 0.0, 0.0, 0.8, 0.25, 0.1];
    let (app, ui) = show(ImageScaleMode::Crop, Some(crop), default());
    let part = get::<ImageNode>(&app, ui.root).rect.expect("a part");
    let wanted = Part::new(50.0, 10.0, 150.0, 90.0);
    let far = (part.min - wanted.min).abs() + (part.max - wanted.max).abs();
    assert!(far.max_element() < 1e-3, "{part:?}");
}

#[test]
fn a_filter_hands_the_picture_to_the_material() {
    let (mut app, ui) = show(ImageScaleMode::Fill, None, GREY);
    let material = |app: &App| {
        let node = get::<MaterialNode<UiImageFilterMaterial>>(app, ui.root);
        let materials = app.world().resource::<Assets<UiImageFilterMaterial>>();
        format!("{:?}", materials.get(&node.0).expect("a material"))
    };
    assert!(
        app.world().get::<ImageNode>(ui.root).is_none(),
        "drawn once"
    );
    let part = get::<Filtered>(&app, ui.root).rect;
    assert_eq!(part, Some(Part::new(50.0, 0.0, 150.0, 100.0)));

    let grey = material(&app);
    assert!(grey.contains("Vec4(50.0, 0.0, 150.0, 100.0)"), "{grey}");
    app.world_mut()
        .get_mut::<UiImageFilter>(ui.root)
        .expect("a filter")
        .saturation = -0.5;
    app.update();
    assert_ne!(material(&app), grey, "a tween reaches the material");

    app.world_mut()
        .entity_mut(ui.root)
        .remove::<UiImageFilter>();
    app.update();
    assert!(app.world().get::<Filtered>(ui.root).is_none());
    assert_eq!(get::<ImageNode>(&app, ui.root).rect, part);
}

#[test]
fn a_clipped_picture_keeps_its_material_without_a_filter() {
    let mut app = app(1080, 2400);
    let mut coin = frame("Coin", [0.0, 0.0, 100.0, 100.0]);
    coin.fills = vec![image("a.png", GREY)];
    let mut window = frame("Window", [0.0, 0.0, 100.0, 100.0]);
    window.clip_children = true;
    window.radii = CornerRadii::all(50.0);
    window.children = vec![coin, text("Label", "Go")];
    let ui = spawn(&mut app, component(window));
    let coin = ui.by_name["Coin"];
    let grade = |app: &App| {
        let node = get::<MaterialNode<UiImageFilterMaterial>>(app, coin);
        let materials = app.world().resource::<Assets<UiImageFilterMaterial>>();
        let look = format!("{:?}", materials.get(&node.0).expect("a material"));
        let grade = look.split("grade: ").nth(1).expect("a grade");
        grade.split(')').next().expect("a vector").to_string()
    };
    assert_eq!(grade(&app), "Vec4(0.0, 0.0, -1.0, 0.0");
    app.world_mut().entity_mut(coin).remove::<UiImageFilter>();
    app.update();
    assert_eq!(grade(&app), "Vec4(0.0, 0.0, 0.0, 0.0");
    assert!(app.world().get::<ImageNode>(coin).is_none(), "drawn once");
}

/// Gives the nodes of `key` a picture of `size`, which stands whole or else fills them.
fn give(app: &mut App, ui: &SpawnedUi, key: &'static str, size: [u32; 2], is_whole: bool) {
    let (ui, picture) = (ui.clone(), texture(app, size));
    let give = move |mut pictures: UiPictures| {
        if is_whole {
            ui.set_bound_picture_contained(key, &picture, &mut pictures)
        } else {
            ui.set_bound_picture(key, &picture, &mut pictures)
        }
    };
    let found = app.world_mut().run_system_once(give);
    assert!(found.expect("a system"), "{key} has a picture");
    app.update();
}

/// Where the picture that `node` draws is, and the part of its file that shows.
fn drawn(app: &App, node: Entity) -> ([f32; 4], Option<Part>) {
    let filtered = app.world().get::<Filtered>(node);
    let plain = app.world().get::<ImageNode>(node);
    let picture = plain.or(filtered.map(|it| &it.0)).expect("a picture");
    (place(app, node), picture.rect)
}

#[test]
fn a_contained_picture_stands_whole_in_the_box_of_the_design() {
    let mut app = app(1080, 2400);
    let old = texture(&mut app, [72, 72]);
    let at = [100.0, 200.0, 44.0, 44.0];
    let node = |constraints, fills| {
        let mut node = pinned("Emblem", at, constraints);
        node.fills = fills;
        node
    };
    let held = |horizontal, vertical| Constraints {
        horizontal,
        vertical,
    };
    let start = held(HConstraint::Left, VConstraint::Top);
    let end = held(HConstraint::Right, VConstraint::Bottom);
    let middle = held(HConstraint::Center, VConstraint::Center);
    let spanned = held(HConstraint::LeftRight, VConstraint::Scale);
    let plain = |mode| art(mode, None, default());
    let cropped = art(
        ImageScaleMode::Crop,
        Some([0.5, 0.0, 0.0, 0.5, 0.0, 0.0]),
        default(),
    );
    let grey = art(ImageScaleMode::Fill, None, GREY);
    let cases = [
        (node(start, vec![plain(ImageScaleMode::Fill)]), None),
        (node(end, vec![plain(ImageScaleMode::Crop)]), None),
        (node(middle, vec![cropped]), None),
        (node(spanned, vec![grey]), None),
        (node(start, vec![plain(ImageScaleMode::Fit)]), Some(0)),
        (
            node(start, vec![solid(RED), plain(ImageScaleMode::Fill)]),
            Some(1),
        ),
    ];
    for (i, (node, layer)) in cases.into_iter().enumerate() {
        let mut card = frame("Card", [0.0, 0.0, 400.0, 600.0]);
        card.children = vec![node];
        let ui = spawn_with(&mut app, component(card), [("a.png", old.clone())]);
        let emblem = ui.by_name["Emblem"];
        let layer = layer.map(|at: usize| get::<Children>(&app, emblem)[at]);
        let layer = layer.unwrap_or(emblem);
        let before = drawn(&app, layer);
        for _ in 0..2 {
            give(&mut app, &ui, "Emblem", [40, 80], true);
            let high = ([111.0, 200.0, 22.0, 44.0], None);
            assert_eq!(drawn(&app, layer), high, "case {i}");
            give(&mut app, &ui, "Emblem", [80, 40], true);
            let wide = ([100.0, 211.0, 44.0, 22.0], None);
            assert_eq!(drawn(&app, layer), wide, "case {i}");
        }
        give(&mut app, &ui, "Emblem", [72, 72], false);
        assert_eq!(drawn(&app, layer), before, "case {i} fills its box again");
        app.world_mut().entity_mut(ui.root).despawn();
    }
}

#[test]
fn only_a_picture_that_fills_its_box_ends_under_the_stroke() {
    let mut app = app(1080, 2400);
    let mut node = frame("Art", [10.0, 10.0, 44.0, 44.0]);
    node.fills = vec![art(ImageScaleMode::Fill, None, default())];
    node.stroke = Some(StrokeSpec::solid(4.0, StrokeAlign::Inside, INK));
    let ui = spawn(&mut app, component(node));
    let layer = get::<Children>(&app, ui.root)[0];
    for (is_whole, border) in [(true, 0), (false, 2), (true, 0)] {
        give(&mut app, &ui, "Art", [40, 80], is_whole);
        assert_eq!(get::<Node>(&app, layer).border, px(border).into());
    }
}

/// An auto layout of `size` that centres `children`.
fn centred(name: &str, size: [f32; 2], children: Vec<UiNode>) -> UiNode {
    let [width, height] = size;
    let layout = LayoutSpec::Flex {
        direction: FlexDir::Row,
        wrap: false,
        gap: 10.0,
        cross_gap: 0.0,
        padding: [0.0; 4].into(),
        strokes_included: true,
        main_align: MainAlign::Center,
        cross_align: CrossAlign::Center,
        width_sizing: AxisSizing::Fixed(width),
        height_sizing: AxisSizing::Fixed(height),
        limits: default(),
        rect: rect([0.0, 0.0, width, height]),
        pin: Some(default()),
    };
    let mut node = UiNode::new(name, name, UiNodeKind::Frame, layout);
    node.children = children;
    node
}

/// A picture of `size` that the auto layout around it places.
fn sample(name: &str, [width, height]: [f32; 2]) -> UiNode {
    let layout = LayoutSpec::FlowItem {
        width_sizing: AxisSizing::Fixed(width),
        height_sizing: AxisSizing::Fixed(height),
        limits: default(),
        rect: rect([0.0, 0.0, width, height]),
    };
    let mut node = UiNode::new(name, name, UiNodeKind::Frame, layout);
    node.fills = vec![art(ImageScaleMode::Crop, None, default())];
    node
}

#[test]
fn a_slot_gives_its_picture_a_box_of_its_own_shape() {
    let mut app = app(1080, 2400);
    let lock = frame("Lock", [0.0, 0.0, 10.0, 10.0]);
    let slots = [
        // As wide as its narrow sample needs it, not as that is.
        (
            [48.0, 48.0],
            vec![sample("Art", [26.0, 46.0]), lock],
            [1.0, 1.0, 46.0, 46.0],
        ),
        (
            [300.0, 100.0],
            vec![sample("Art", [40.0, 40.0])],
            [130.0, 30.0, 40.0, 40.0],
        ),
        // Next to something it keeps to its own box.
        (
            [100.0, 48.0],
            vec![sample("Art", [20.0, 40.0]), sample("Next", [30.0, 30.0])],
            [20.0, 14.0, 20.0, 20.0],
        ),
    ];
    for (size, children, wanted) in slots {
        let has_next = children.iter().any(|it| it.name == "Next");
        let ui = spawn(&mut app, component(centred("Slot", size, children)));
        let next = |app: &App| has_next.then(|| exact_place(app, ui.by_name["Next"]));
        let before = next(&app);
        give(&mut app, &ui, "Slot/Art", [70, 70], true);
        assert_eq!(drawn(&app, ui.by_name["Art"]).0, wanted);
        assert_eq!(next(&app), before, "nothing else moves");
        app.world_mut().entity_mut(ui.root).despawn();
    }
}

#[test]
fn a_part_takes_the_whole_node_after_a_contained_picture() {
    let mut app = app(1080, 2400);
    let mut node = frame("Art", [10.0, 10.0, 44.0, 44.0]);
    node.fills = vec![art(ImageScaleMode::Fill, None, default())];
    let ui = spawn(&mut app, screen(vec![node]));
    give(&mut app, &ui, "Art", [40, 80], true);
    let icon = UiTreeAsset {
        tree: component(frame("Icon", [0.0, 0.0, 88.0, 88.0])),
        images: default(),
        sets: default(),
    };
    ui.set_bound_instance("Art", &icon, &mut app.world_mut().commands());
    app.update();
    for name in ["Art", "Icon"] {
        let node = ui.get(name).expect("a node");
        assert_eq!(exact_place(&app, node), [10.0, 10.0, 44.0, 44.0], "{name}");
    }
}
