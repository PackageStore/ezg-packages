//! The nodes that strokes in a gradient are drawn on.

mod common;

use bevy::prelude::*;
use common::*;
use figcraft_bevy::UiTreeAsset;
use figcraft_bevy::schema::*;

const PLACE: [f32; 4] = [10.0, 20.0, 100.0, 60.0];

fn rim(name: &str, align: StrokeAlign) -> UiNode {
    let stop = |position, srgb| GradientStop { position, srgb };
    let mut rim = frame(name, PLACE);
    rim.stroke = Some(StrokeSpec {
        weight: 4.0,
        align,
        paint: StrokePaint::LinearGradient {
            from: [0.5, 0.0],
            to: [0.5, 1.0],
            stops: vec![stop(0.0, RED), stop(1.0, INK)],
        },
    });
    rim
}

fn card(children: Vec<UiNode>) -> UiTree {
    let mut card = frame("Card", [0.0, 0.0, 400.0, 200.0]);
    card.children = children;
    component(card)
}

/// The nodes in `entity`.
fn layers(app: &App, entity: Entity) -> Vec<Entity> {
    let children = app.world().get::<Children>(entity);
    children.map(|it| it.to_vec()).unwrap_or_default()
}

#[test]
fn a_stroke_inside_an_empty_box_needs_no_node_of_its_own() {
    let mut app = app(1080, 2400);
    let ui = spawn(&mut app, card(vec![rim("Rim", StrokeAlign::Inside)]));
    let rim = ui.by_name["Rim"];
    assert_eq!(layers(&app, rim), []);
    assert_eq!(place(&app, rim), PLACE);
    assert_eq!(get::<Node>(&app, rim).border, UiRect::all(px(4)));
    let shows = |color: &BorderColor| *color != BorderColor::all(Color::NONE);
    assert!(!app.world().get::<BorderColor>(rim).is_some_and(shows));
    assert!(app.world().get::<Outline>(rim).is_none());
}

#[test]
fn a_stroke_lies_over_the_fill_and_under_the_children() {
    let mut app = app(1080, 2400);
    let mut plate = rim("Plate", StrokeAlign::Outside);
    plate.fills = vec![solid(RED)];
    plate.children = vec![frame("Title", [5.0, 5.0, 20.0, 20.0])];
    let ui = spawn(&mut app, card(vec![plate]));
    let [fill, stroke, title] = layers(&app, ui.by_name["Plate"])[..] else {
        panic!("a fill, a stroke and a title");
    };
    assert_eq!(place(&app, fill), PLACE);
    assert_eq!(title, ui.by_name["Title"]);
    let [x, y, width, height] = place(&app, stroke);
    let [left, top, wide, high] = PLACE;
    let room = left - x;
    assert!(room >= 4.0, "{room} around the box is less than the stroke");
    let around = [
        left - room,
        top - room,
        wide + 2.0 * room,
        high + 2.0 * room,
    ];
    assert_eq!([x, y, width, height], around);
}

#[test]
fn a_part_in_a_box_leaves_nothing_of_its_stroke() {
    let icon = UiTreeAsset {
        tree: card(vec![rim("Inner", StrokeAlign::Center)]),
        images: default(),
        sets: default(),
    };
    let mut app = app(1080, 2400);
    let nodes = vec![rim("Rim", StrokeAlign::Inside), frame("Plain", PLACE)];
    let ui = spawn(&mut app, card(nodes));
    let archetypes = |app: &App| {
        let nodes = ["Rim", "Plain"].map(|key| app.world().entity(ui.by_name[key]));
        nodes.map(|node| node.archetype().id())
    };
    let [rim, plain] = archetypes(&app);
    assert_ne!(rim, plain, "the stroke is on the node");
    for key in ["Rim", "Plain"] {
        let mut commands = app.world_mut().commands();
        assert!(ui.set_bound_subtree(key, &icon, None, &mut commands));
    }
    app.update();
    let [rim, plain] = archetypes(&app);
    assert_eq!(rim, plain, "a part of the stroke is left");
}
