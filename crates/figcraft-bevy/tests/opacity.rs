//! Fades.

mod common;

use bevy::camera::Hdr;
use bevy::prelude::*;
use bevy::render::render_resource::{TextureFormat, TextureUsages};
use common::*;
use figcraft_bevy::UiOpacity;
use figcraft_bevy::schema::*;

fn card(name: &str) -> UiTree {
    let mut card = frame(name, [0.0, 0.0, 400.0, 200.0]);
    card.fills = vec![solid([1.0, 0.0, 0.0, 0.8])];
    card.children = vec![text("Label", "Go")];
    component(card)
}

fn set(app: &mut App, entity: Entity, opacity: f32) {
    app.world_mut()
        .entity_mut(entity)
        .insert(UiOpacity(opacity));
    app.update();
}

fn alphas(app: &App, root: Entity) -> [f32; 2] {
    let label = get::<Children>(app, root)[0];
    let face = get::<figcraft_bevy::UiText>(app, label)
        .face()
        .expect("a face");
    let fill = get::<BackgroundColor>(app, root).0.alpha();
    [fill, get::<TextColor>(app, face).0.alpha()]
}

#[test]
fn a_tree_fades_and_comes_back() {
    let mut app = app(1080, 2400);
    let ui = spawn(&mut app, card("Card"));
    assert_eq!(alphas(&app, ui.root), [0.8, 1.0]);
    for (opacity, wanted) in [(0.5, [0.4, 0.5]), (0.0, [0.0, 0.0]), (1.0, [0.8, 1.0])] {
        set(&mut app, ui.root, opacity);
        assert_eq!(alphas(&app, ui.root), wanted);
    }
}

#[test]
fn nested_trees_multiply() {
    let mut app = app(1080, 2400);
    let outer = spawn(&mut app, card("Outer"));
    let inner = spawn(&mut app, card("Inner"));
    app.world_mut().entity_mut(outer.root).add_child(inner.root);
    app.world_mut()
        .entity_mut(inner.root)
        .insert(UiOpacity(0.5));
    set(&mut app, outer.root, 0.5);
    assert_eq!(alphas(&app, inner.root), [0.2, 0.25]);
    set(&mut app, inner.root, 1.0);
    assert_eq!(alphas(&app, inner.root), [0.4, 0.5]);
    set(&mut app, outer.root, 1.0);
    assert_eq!(alphas(&app, inner.root), [0.8, 1.0]);
}

/// Size and format of the pictures that groups fade in.
fn pictures(app: &App) -> Vec<(UVec2, TextureFormat)> {
    let images = app.world().resource::<Assets<Image>>();
    let is_target = |image: &&Image| {
        let usage = image.texture_descriptor.usage;
        usage.contains(TextureUsages::RENDER_ATTACHMENT)
    };
    let all = images.iter().map(|(_, image)| image);
    all.inspect(|image| assert!(image.size().min_element() > 0, "{:?}", image.size()))
        .filter(is_target)
        .map(|image| (image.size(), image.texture_descriptor.format))
        .collect()
}

#[test]
fn a_faded_group_beyond_the_screen_has_no_picture_until_it_shows() {
    let beyond = [
        ("below", [100.0, 2500.0]),
        ("above", [100.0, -300.0]),
        ("right", [1200.0, 100.0]),
        ("left", [-500.0, 100.0]),
    ];
    for (side, [x, y]) in beyond {
        let mut app = app(1080, 2400);
        let mut group = frame("Group", [x, y, 400.0, 200.0]);
        group.opacity = 0.5;
        group.children = vec![text("Label", "Go")];
        let ui = spawn(&mut app, screen(vec![group]));
        assert_eq!(pictures(&app), [], "{side}");

        let mut cameras = app.world_mut().query_filtered::<Entity, With<Camera>>();
        let camera = cameras.single(app.world()).expect("a camera");
        app.world_mut().entity_mut(camera).insert(Hdr);
        app.update();
        assert_eq!(pictures(&app), [], "{side}, in another format");

        let onto_the_screen = UiTransform::from_translation(Val2::px(100.0 - x, 100.0 - y));
        let mut group = app.world_mut().entity_mut(ui.by_name["Group"]);
        group.insert(onto_the_screen);
        app.update();
        let wanted = (UVec2::new(448, 256), TextureFormat::Rgba16Float);
        assert_eq!(pictures(&app), [wanted], "{side}, on the screen");
    }
}
