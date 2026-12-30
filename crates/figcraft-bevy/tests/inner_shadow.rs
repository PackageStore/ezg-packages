//! The nodes that shadows in boxes are drawn on.

mod common;

use bevy::prelude::*;
use common::*;
use figcraft_bevy::UiTreeAsset;
use figcraft_bevy::schema::*;

const PLACE: [f32; 4] = [10.0, 20.0, 100.0, 60.0];

fn shaded(name: &str) -> UiNode {
    let mut shaded = frame(name, PLACE);
    shaded.fills = vec![solid(RED)];
    shaded.inner_shadows = vec![InnerShadowSpec {
        offset: [0.0, 4.0],
        blur: 8.0,
        spread: 0.0,
        color_srgb: INK,
    }];
    shaded
}

fn card(children: Vec<UiNode>) -> UiTree {
    let mut card = frame("Card", [0.0, 0.0, 400.0, 200.0]);
    card.children = children;
    component(card)
}

fn layers(app: &App, entity: Entity) -> Vec<Entity> {
    let children = app.world().get::<Children>(entity);
    children.map(|it| it.to_vec()).unwrap_or_default()
}

#[test]
fn a_box_without_a_stroke_needs_no_node_for_the_shadows_in_it() {
    let mut app = app(1080, 2400);
    let mut empty = shaded("Empty");
    empty.fills.clear();
    let ui = spawn(&mut app, card(vec![shaded("Button"), empty]));
    for name in ["Button", "Empty"] {
        assert_eq!(layers(&app, ui.by_name[name]), [], "{name}");
    }
}

#[test]
fn shadows_lie_over_the_fill_and_under_the_stroke_and_the_children() {
    let mut app = app(1080, 2400);
    let mut plate = shaded("Plate");
    plate.stroke = Some(StrokeSpec::solid(4.0, StrokeAlign::Inside, INK));
    plate.children = vec![frame("Title", [5.0, 5.0, 20.0, 20.0])];
    let mut photo = shaded("Photo");
    photo.fills = vec![image("coin.png", default())];
    let ui = spawn(&mut app, card(vec![plate, photo]));
    let [fill, shadows, stroke, title] = layers(&app, ui.by_name["Plate"])[..] else {
        panic!("a fill, the shadows, a stroke and a title");
    };
    assert_eq!(title, ui.by_name["Title"]);
    for layer in [fill, shadows, stroke] {
        assert_eq!(place(&app, layer), PLACE);
    }
    assert!(app.world().get::<BorderColor>(stroke).is_some());
    let of_photo = layers(&app, ui.by_name["Photo"]);
    assert_eq!(of_photo.len(), 2, "the picture and the shadows");
}

#[test]
fn a_part_in_a_box_leaves_nothing_of_the_shadows_in_it() {
    let icon = UiTreeAsset {
        tree: card(vec![shaded("Inner")]),
        images: default(),
        sets: default(),
    };
    let mut app = app(1080, 2400);
    let ui = spawn(
        &mut app,
        card(vec![shaded("Button"), frame("Plain", PLACE)]),
    );
    let archetypes = |app: &App| {
        let nodes = ["Button", "Plain"].map(|key| app.world().entity(ui.by_name[key]));
        nodes.map(|node| node.archetype().id())
    };
    let [button, plain] = archetypes(&app);
    assert_ne!(button, plain, "the shadows are on the node");
    for key in ["Button", "Plain"] {
        let mut commands = app.world_mut().commands();
        assert!(ui.set_bound_subtree(key, &icon, None, &mut commands));
    }
    app.update();
    let [button, plain] = archetypes(&app);
    assert_eq!(button, plain, "a part of the shadows is left");
}
