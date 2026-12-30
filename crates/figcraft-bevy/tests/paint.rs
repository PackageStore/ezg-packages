//! What the nodes draw with.

mod common;

use bevy::prelude::*;
use bevy::ui::widget::NodeImageMode;
use bevy::ui::{BackgroundGradient, Gradient};
use common::*;
use figcraft_bevy::Filtered;
use figcraft_bevy::schema::*;

fn spawn_alone(node: UiNode) -> (App, Entity) {
    let mut app = app(1080, 2400);
    let ui = spawn(&mut app, component(node));
    (app, ui.root)
}

fn stroke(align: StrokeAlign) -> Option<StrokeSpec> {
    Some(StrokeSpec::solid(4.0, align, INK))
}

fn color([r, g, b, a]: [f32; 4]) -> Color {
    Color::srgba(r, g, b, a)
}

#[test]
fn a_shape_has_its_corners_fill_and_border() {
    let mut node = frame("Card", [0.0, 0.0, 400.0, 200.0]);
    node.radii = [8.0, 12.0, 16.0, 20.0].into();
    node.fills = vec![solid(RED)];
    node.stroke = stroke(StrokeAlign::Inside);
    node.opacity = 0.5;
    let (app, card) = spawn_alone(node);

    let node = get::<Node>(&app, card);
    assert_eq!((node.width, node.height), (px(400), px(200)));
    assert_eq!(node.border_radius, BorderRadius::px(8.0, 12.0, 16.0, 20.0));
    assert_eq!(node.border, UiRect::all(px(4)));
    let half = |[r, g, b, _]: [f32; 4]| color([r, g, b, 0.5]);
    assert_eq!(get::<BackgroundColor>(&app, card).0, half(RED));
    assert_eq!(*get::<BorderColor>(&app, card), BorderColor::all(half(INK)));
}

#[test]
fn an_outer_stroke_is_an_outline() {
    let mut node = frame("Card", [0.0, 0.0, 400.0, 200.0]);
    node.stroke = stroke(StrokeAlign::Outside);
    let (app, card) = spawn_alone(node);
    assert_eq!(get::<Node>(&app, card).border, UiRect::all(px(0)));
    let outline = get::<Outline>(&app, card);
    assert_eq!((outline.width, outline.offset), (px(4), px(0)));
    assert_eq!(outline.color, color(INK));
}

#[test]
fn a_veil_is_as_dense_as_in_the_design_file() {
    let mut node = frame("Veil", [0.0, 0.0, 400.0, 200.0]);
    node.fills = vec![FillSpec::Solid {
        srgb: [0.0, 0.0, 0.0, 0.6],
        linear_veil_ink: true,
    }];
    let (app, veil) = spawn_alone(node);
    let shown = get::<BackgroundColor>(&app, veil).0.to_linear();
    assert_eq!(shown.to_f32_array(), veil_linear_rgba([0.0; 3], 0.6));
    assert!(shown.alpha > 0.6, "linear light needs a denser veil");
}

#[test]
fn a_plate_is_sliced() {
    let mut node = frame("Plate", [0.0, 0.0, 400.0, 200.0]);
    node.fills = vec![FillSpec::NineSlice {
        asset_path: "plate.png".into(),
        slice: NineSliceSpec {
            border: [10.0, 20.0, 30.0, 40.0],
            max_corner_scale: 1.0,
        },
        tint_srgb: None,
        filters: default(),
    }];
    let (app, plate) = spawn_alone(node);
    let picture = get::<ImageNode>(&app, plate);
    let NodeImageMode::Sliced(slicer) = &picture.image_mode else {
        panic!("{:?}", picture.image_mode);
    };
    assert_eq!(slicer.border.min_inset, Vec2::new(10.0, 20.0));
    assert_eq!(slicer.border.max_inset, Vec2::new(30.0, 40.0));
    assert_eq!(slicer.max_corner_scale, 1.0);
    assert_eq!(picture.visual_box, VisualBox::BorderBox);
    assert_eq!(picture.color, Color::linear_rgba(1.0, 1.0, 1.0, 1.0));
}

#[test]
fn a_tile_keeps_the_scale_of_the_design_file() {
    let mut node = frame("Floor", [0.0, 0.0, 400.0, 200.0]);
    let mut tiles = image("tile.png", default());
    if let FillSpec::Image {
        scale_mode,
        tile_scale,
        ..
    } = &mut tiles
    {
        (*scale_mode, *tile_scale) = (ImageScaleMode::Tile, 0.865);
    }
    node.fills = vec![tiles];
    let (app, floor) = spawn_alone(node);
    let wanted = NodeImageMode::Tiled {
        tile_x: true,
        tile_y: true,
        stretch_value: 0.865,
    };
    assert_eq!(get::<ImageNode>(&app, floor).image_mode, wanted);
}

#[test]
fn a_gradient_runs_as_drawn() {
    let stop = |position, srgb| GradientStop { position, srgb };
    let mut node = frame("Bar", [0.0, 0.0, 400.0, 200.0]);
    node.fills = vec![FillSpec::LinearGradient {
        from: [0.5, 0.0],
        to: [0.5, 1.0],
        stops: vec![stop(0.0, RED), stop(1.0, INK)],
    }];
    let (app, bar) = spawn_alone(node);
    let gradient = &get::<BackgroundGradient>(&app, bar).0[0];
    let Gradient::Linear(gradient) = gradient else {
        panic!("{gradient:?}");
    };
    assert!((gradient.angle - std::f32::consts::PI).abs() < 1e-5, "down");
    let stops = gradient.stops.iter().map(|stop| (stop.color, stop.point));
    let wanted = [(color(RED), percent(0)), (color(INK), percent(100))];
    assert!(stops.eq(wanted), "{:?}", gradient.stops);
}

#[test]
fn stacked_fills_lie_under_the_children() {
    let mut node = frame("Card", [0.0, 0.0, 400.0, 200.0]);
    node.fills = vec![solid(RED), image("coin.png", default())];
    node.stroke = stroke(StrokeAlign::Inside);
    node.children = vec![frame("Title", [20.0, 20.0, 100.0, 40.0])];
    let mut app = app(1080, 2400);
    let ui = spawn(&mut app, component(node));

    let children = get::<Children>(&app, ui.root);
    let [red, coin, ring, title] = children[..] else {
        panic!("{children:?}");
    };
    assert_eq!(get::<BackgroundColor>(&app, red).0, color(RED));
    let is_cut = app.world().get::<Filtered>(coin).is_some();
    assert!(is_cut, "the material ends it under the stroke");
    assert_eq!(
        *get::<BorderColor>(&app, ring),
        BorderColor::all(color(INK))
    );
    assert_eq!(title, ui.by_name["Title"]);
    for layer in [red, coin, ring] {
        assert_eq!(place(&app, layer), place(&app, ui.root));
    }
}

/// The borders of the nodes that draw `fill` and a stroke of 4 over it, and what the first shows.
fn borders(fill: FillSpec, alpha: f32, opacity: f32) -> ([UiRect; 2], Option<VisualBox>) {
    let mut node = frame("Card", [0.0, 0.0, 400.0, 200.0]);
    let [r, g, b, _] = INK;
    node.fills = vec![solid(RED), fill];
    node.stroke = Some(StrokeSpec::solid(
        4.0,
        StrokeAlign::Inside,
        [r, g, b, alpha],
    ));
    node.opacity = opacity;
    let (app, card) = spawn_alone(node);
    let layers = get::<Children>(&app, card);
    let [_, fill, ring] = layers[..] else {
        panic!("{layers:?}");
    };
    let picture = app.world().get::<ImageNode>(fill);
    let borders = [fill, ring].map(|layer| get::<Node>(&app, layer).border);
    (borders, picture.map(|it| it.visual_box))
}

#[test]
fn a_fill_ends_under_the_middle_of_an_opaque_stroke() {
    let wide = |width: f32| UiRect::all(px(width));
    let tiles = |mode| {
        let mut tiles = image("tile.png", default());
        if let FillSpec::Image { scale_mode, .. } = &mut tiles {
            *scale_mode = mode;
        }
        tiles
    };
    let tucked = [wide(2.0), wide(4.0)];
    assert_eq!(borders(solid(RED), 1.0, 1.0), (tucked, None));
    let inside = Some(VisualBox::PaddingBox);
    let tiled = borders(tiles(ImageScaleMode::Tile), 1.0, 1.0);
    assert_eq!(tiled, (tucked, inside));

    let whole = [wide(0.0), wide(4.0)];
    assert_eq!(borders(solid(RED), 0.5, 1.0), (whole, None), "shows below");
    assert_eq!(borders(solid(RED), 1.0, 0.5), (whole, None), "fades");
    let fitted = borders(tiles(ImageScaleMode::Fit), 1.0, 1.0);
    assert_eq!(fitted.0, whole, "has edges of its own");
}

#[test]
fn only_corners_that_bevy_would_visibly_cut_need_a_material() {
    for (corner, height, is_cut) in [
        (7.0, 13.0, false),
        (100.0, 200.0, false),
        (110.0, 200.0, true),
    ] {
        let mut node = frame("Arch", [0.0, 0.0, 400.0, height]);
        node.radii = [corner, corner, 0.0, 0.0].into();
        node.fills = vec![solid(RED)];
        let (app, arch) = spawn_alone(node);
        let is_material = app.world().get::<Filtered>(arch).is_some();
        assert_eq!(is_material, is_cut, "{corner} on {height}");
    }
}
