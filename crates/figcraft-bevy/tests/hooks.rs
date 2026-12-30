//! What a game does with nodes when they spawn, and where it finds them before they do.

mod common;

use bevy::prelude::*;
use bevy::ui_widgets::Activate;
use common::sets::{Game, host, set, variant};
use common::*;
use figcraft_bevy::schema::{Rect, *};
use figcraft_bevy::{
    SpawnedUi, UiDress, UiTreeAsset, spawn_ui_subtree, spawn_ui_tree, spawn_ui_tree_with,
};

#[derive(Component, Clone, Debug, PartialEq)]
struct Order(&'static str);

#[derive(Component, Clone)]
struct Cost;

/// Names of the buttons that were pressed.
#[derive(Resource, Default)]
struct Pressed(Vec<String>);

/// How often a hook ran on a node.
#[derive(Component, Default)]
struct Runs(u32);

fn count(node: &mut EntityCommands) {
    node.entry::<Runs>()
        .or_default()
        .and_modify(|mut it| it.0 += 1);
}

fn press(press: On<Activate>, names: Query<&Name>, mut pressed: ResMut<Pressed>) {
    let name = names.get(press.entity).expect("a name");
    pressed.0.push(name.to_string());
}

fn button(name: &str) -> UiNode {
    let mut button = frame(name, [0.0, 0.0, 80.0, 40.0]);
    button.bind = Some(BindSpec {
        interactive: true,
        ..default()
    });
    button.children = vec![text("Label", "Go")];
    button
}

fn part() -> UiTreeAsset {
    let mut part = frame("Part", [0.0, 0.0, 80.0, 40.0]);
    part.children = vec![button("Btn")];
    UiTreeAsset {
        tree: component(part),
        images: default(),
        sets: default(),
    }
}

/// A card that shows `A` and has a `Btn` in each variant, a `Btn` beside it and an empty slot.
fn game() -> Game {
    let root = |state: &str| variant(state, vec![button("Btn")]);
    let cards = set("Card", vec![root("A"), root("B")]);
    let card = host("Card", "card.ui.json", root("A"));
    let slot = frame("Slot", [500.0, 0.0, 80.0, 40.0]);
    let mut game = Game::new(
        vec![card, button("Btn"), slot],
        vec![("card.ui.json", cards)],
    );
    game.app.init_resource::<Pressed>();
    game
}

fn spawn_dressed(game: &mut Game, dress: &UiDress) -> SpawnedUi {
    let (screen, dress) = (game.screen.clone(), dress.clone());
    let spawn = move |mut commands: Commands, trees: Res<Assets<UiTreeAsset>>| {
        spawn_ui_tree_with(&mut commands, &screen, &trees, &dress)
    };
    let ui = game.run(spawn);
    game.app.update();
    ui
}

/// The card shows its other variant, and the slot takes a part with a `Btn`.
fn bring_more(game: &mut Game, ui: &SpawnedUi) {
    let (late, part) = (ui.clone(), part());
    game.run(move |mut commands: Commands, mut states: Query<_>| {
        assert!(late.set_bound_state("Card", "B", &mut states));
        assert!(late.set_bound_instance("Slot", &part, &mut commands));
    });
    game.app.update();
    assert_eq!(ui.all("Btn").count(), 4, "in A, B, the screen and the slot");
}

/// Every node of `key` had its hooks once.
#[track_caller]
fn assert_wired(game: &mut Game, ui: &SpawnedUi, key: &str) {
    game.app.world_mut().resource_mut::<Pressed>().0.clear();
    let nodes: Vec<Entity> = ui.all(key).collect();
    for node in &nodes {
        assert_eq!(get::<Runs>(&game.app, *node).0, 1);
        game.app.world_mut().trigger(Activate { entity: *node });
    }
    let pressed = &game.app.world().resource::<Pressed>().0;
    assert_eq!(*pressed, vec!["Btn"; nodes.len()]);
}

#[test]
fn a_dress_wires_the_nodes_of_every_variant_and_part() {
    let mut game = game();
    let mut dress = UiDress::default();
    dress
        .with("Btn", count)
        .with("Btn", |node| {
            node.observe(press);
        })
        .insert("Card/Btn", (Order("first"), Cost))
        .insert("Btn", Order("last"))
        .insert("Slot/Part", Order("part"));
    let ui = spawn_dressed(&mut game, &dress);
    assert_eq!(ui.all("Btn").count(), 2);
    assert_wired(&mut game, &ui, "Btn");

    bring_more(&mut game, &ui);
    assert_wired(&mut game, &ui, "Btn");
    for node in ui.all("Btn") {
        assert_eq!(*get::<Order>(&game.app, node), Order("last"));
    }
    let has_cost = |node: Entity| game.app.world().get::<Cost>(node).is_some();
    assert!(ui.all("Card/Btn").all(has_cost), "both hooks count");
    assert_eq!(ui.all("Btn").filter(|node| has_cost(*node)).count(), 2);
    let part = ui.get("Slot/Part").expect("a part");
    assert_eq!(*get::<Order>(&game.app, part), Order("part"));
}

#[test]
fn a_tree_that_is_here_wires_what_comes_later() {
    let mut game = game();
    let screen = game.screen.clone();
    // In the system that spawns it, so its nodes are not in the world yet.
    let ui = game.run(move |mut commands: Commands| {
        let ui = spawn_ui_tree(&mut commands, &screen);
        assert!(ui.with_bound("Btn", &mut commands, count));
        assert!(ui.with_bound("Btn", &mut commands, |node| {
            node.observe(press);
        }));
        assert!(ui.insert_bound("Btn", (Order("first"), Cost), &mut commands));
        assert!(ui.insert_bound("Btn", Order("last"), &mut commands));
        assert!(!ui.insert_bound("Slot/Part", Order("part"), &mut commands));
        ui
    });
    game.app.update();
    assert_wired(&mut game, &ui, "Btn");

    bring_more(&mut game, &ui);
    assert_wired(&mut game, &ui, "Btn");
    for node in ui.all("Btn") {
        assert_eq!(*get::<Order>(&game.app, node), Order("last"));
        assert!(game.app.world().get::<Cost>(node).is_some());
    }
    let part = ui.get("Slot/Part").expect("a part");
    assert_eq!(*get::<Order>(&game.app, part), Order("part"));
}

/// A game may want other values than those of the design, and a hook may ask the tree.
#[test]
fn a_hook_has_the_last_word_and_may_ask_the_tree() {
    let mut game = game();
    let mut dress = UiDress::default();
    dress.insert("Card", (Pickable::default(), BackgroundColor(Color::WHITE)));
    let ui = spawn_dressed(&mut game, &dress);
    let card = ui.get("Card").expect("a card");
    assert_eq!(*get::<Pickable>(&game.app, card), Pickable::default());
    assert_eq!(get::<BackgroundColor>(&game.app, card).0, Color::WHITE);

    let tree = ui.clone();
    let ask = move |mut commands: Commands| {
        let asked = tree.clone();
        tree.with_bound("Btn", &mut commands, move |node| {
            assert!(asked.all("Btn").any(|it| it == node.id()));
        })
    };
    assert!(game.run(ask));
    bring_more(&mut game, &ui);
}

#[test]
fn a_bind_takes_the_hooks_of_a_name() {
    let named = frame("play", [0.0, 100.0, 80.0, 40.0]);
    let play = bound(frame("Btn-Play", [0.0, 0.0, 80.0, 40.0]), "play");
    let twice = bound(frame("shop", [0.0, 200.0, 80.0, 40.0]), "shop");
    let mut game = Game::new(vec![play, named, twice], vec![]);
    let mut dress = UiDress::default();
    dress.with("play", count).with("shop", count);
    let ui = spawn_dressed(&mut game, &dress);
    let runs = |name: &str| game.app.world().get::<Runs>(ui.by_name[name]);
    assert_eq!(runs("Btn-Play").expect("a hook").0, 1);
    assert!(runs("play").is_none());
    assert_eq!(runs("shop").expect("a hook").0, 1, "once, not twice");
}

/// The box a game lays out before the part is here is the one of the part.
#[test]
fn an_area_is_where_the_same_key_spawns() {
    let mut app = app(1080, 2400);
    let hit = |x: f32| frame("Hit", [x, -10.0, 60.0, 60.0]);
    let mut open = variant("Open", vec![hit(5.0)]);
    open.children.push(bound(hit(90.0), "far"));
    let bar = host("Bar", "bar.ui.json", open);
    let asset = UiTreeAsset {
        tree: screen(vec![hit(700.0), bar]),
        images: default(),
        sets: default(),
    };
    let ui = spawn_ui_tree(&mut app.world_mut().commands(), &asset);
    app.update();
    for key in ["Hit", "Bar", "Bar/Hit", "Bar/State=Open/Hit", "far"] {
        let Rect {
            x,
            y,
            width,
            height,
        } = asset.area(key).expect("an area");
        let node = ui.get(key).expect("a node");
        assert_eq!(place(&app, node), [x, y, width, height], "{key}");
        let part = spawn_ui_subtree(&mut app.world_mut().commands(), &asset, key);
        app.update();
        let size = exact_place(&app, part.expect("a part").root);
        assert_eq!(size[2..], [width, height], "{key} alone");
    }
    let hits = asset.child_areas("Bar/State=Open");
    assert_eq!(hits.len(), 2);
    assert_eq!(asset.area("Bar/Missing"), None);
}
