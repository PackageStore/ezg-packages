//! How a game reaches the nodes of a tree.

mod common;

use bevy::ecs::system::RunSystemOnce;
use bevy::prelude::*;
use bevy::ui_widgets::Button;
use common::*;
use figcraft_bevy::schema::*;
use figcraft_bevy::{SpawnedUi, UiBind, UiText};

fn tagged(name: &str, bind: BindSpec) -> UiNode {
    let mut node = frame(name, [0.0, 0.0, 100.0, 40.0]);
    node.bind = Some(bind);
    node
}

fn hud() -> UiTree {
    let mut row = frame("Row", [0.0, 0.0, 400.0, 40.0]);
    row.children = vec![text("Cost", "1")];
    let mut second = frame("Row", [0.0, 50.0, 400.0, 40.0]);
    second.children = vec![text("Cost", "2")];
    let mut slot = tagged(
        "Portrait",
        BindSpec {
            rect_only: true,
            ..default()
        },
    );
    slot.fills = vec![solid(RED)];
    slot.children = vec![frame("Sample", [0.0, 0.0, 10.0, 10.0])];
    screen(vec![
        row,
        second,
        slot,
        tagged(
            "Btn-Play",
            BindSpec {
                bind_id: Some("play".into()),
                interactive: true,
                ..default()
            },
        ),
        tagged(
            "Note",
            BindSpec {
                role: Some(BindSpec::ROLE_PLACEHOLDER.into()),
                ..default()
            },
        ),
    ])
}

#[test]
fn binds_are_found_by_key_and_by_query() {
    let mut app = app(1080, 2400);
    let ui = spawn(&mut app, hud());
    let play = ui.binds["play"];
    assert_eq!(ui.get("play"), Some(play));
    assert_eq!(ui.get("Btn-Play"), Some(play), "the name works too");
    assert_eq!(ui.get("Missing"), None);

    let mut binds = app.world_mut().query::<(Entity, &UiBind)>();
    let mut binds = binds.iter(app.world());
    let found = binds.find(|(_, bind)| bind.bind_id.as_deref() == Some("play"));
    assert_eq!(found.map(|(entity, _)| entity), Some(play));
}

#[test]
fn a_repeated_name_keeps_every_node() {
    let mut app = app(1080, 2400);
    let ui = spawn(&mut app, hud());
    let costs: Vec<Entity> = ui.all("Cost").collect();
    assert_eq!(costs.len(), 2);
    assert_eq!(ui.by_name["Cost"], costs[0]);
    assert!(place(&app, costs[0])[1] < place(&app, costs[1])[1]);
}

#[test]
fn only_controls_take_the_pointer() {
    let mut app = app(1080, 2400);
    let ui = spawn(&mut app, hud());
    let play = ui.binds["play"];
    assert_eq!(*get::<Pickable>(&app, play), Pickable::default());
    assert!(app.world().get::<Button>(play).is_some());
    for name in ["Screen", "Row", "Cost"] {
        let node = ui.by_name[name];
        assert_eq!(*get::<Pickable>(&app, node), Pickable::IGNORE, "{name}");
    }
}

#[test]
fn what_the_game_draws_is_left_out() {
    let mut app = app(1080, 2400);
    let ui = spawn(&mut app, hud());
    let slot = ui.by_name["Portrait"];
    assert_eq!(place(&app, slot), [0.0, 0.0, 100.0, 40.0]);
    assert!(
        app.world()
            .get::<BackgroundColor>(slot)
            .is_none_or(|it| it.0.alpha() == 0.0)
    );
    assert_eq!(ui.get("Sample"), None, "the box only");
    assert_eq!(ui.get("Note"), None, "a placeholder");
}

#[test]
fn a_hidden_node_takes_no_room() {
    let mut app = app(1080, 2400);
    let ui = spawn(&mut app, hud());
    let play = ui.binds["play"];
    let show = |app: &mut App, shown: bool| {
        let ui = ui.clone();
        let show =
            move |mut nodes: Query<&mut Node>| ui.set_bound_visible("play", shown, &mut nodes);
        app.world_mut().run_system_once(show).expect("a system")
    };
    assert!(show(&mut app, false));
    assert_eq!(get::<Node>(&app, play).display, Display::None);
    assert!(show(&mut app, true));
    assert_eq!(get::<Node>(&app, play).display, Display::Flex);
}

/// `name`, with a title and a bar that holds a value and its fill.
fn stat(name: &str, y: f32, value: &str) -> UiNode {
    let mut bar = frame("Bar", [0.0, 40.0, 400.0, 40.0]);
    bar.children = vec![frame("Fill", [0.0, 0.0, 200.0, 40.0]), text("Value", value)];
    let mut stat = frame(name, [0.0, y, 400.0, 80.0]);
    stat.children = vec![text("Title", name), bar];
    stat
}

/// Two stats in a popup, and a value beside them.
fn result() -> UiTree {
    let mut popup = frame("Popup", [100.0, 200.0, 400.0, 300.0]);
    popup.children = vec![stat("Enemy", 0.0, "10"), stat("Ours", 100.0, "20")];
    screen(vec![popup, text("Value", "30")])
}

fn words(app: &App, ui: &SpawnedUi, key: &str) -> Vec<String> {
    let texts = ui.all(key).map(|it| get::<UiText>(app, it));
    texts.map(|text| text.value.clone()).collect()
}

#[test]
fn a_path_tells_apart_layers_of_one_name() {
    let mut app = app(1080, 2400);
    let ui = spawn(&mut app, result());
    let found = |key: &str| words(&app, &ui, key);
    assert_eq!(found("Value"), ["10", "20", "30"]);
    assert_eq!(found("Bar/Value"), ["10", "20"]);
    assert_eq!(found("Enemy/Bar/Value"), ["10"]);
    assert_eq!(found("Popup/Ours/Bar/Value"), ["20"]);
    assert_eq!(found("Screen/Popup/Ours/Bar/Value"), ["20"]);
    assert_eq!(found("Screen/Value"), ["30"]);
    assert_eq!(ui.get("Ours/Title"), ui.all("Title").nth(1));
}

#[test]
fn a_path_leaves_out_no_layer_and_cuts_no_name() {
    let mut app = app(1080, 2400);
    let ui = spawn(&mut app, result());
    let wrong = [
        "Enemy/Value",
        "Popup/Value",
        "nemy/Bar/Value",
        "Bar/alue",
        "Above/Screen/Value",
        "Value/Bar",
        "/Value",
        "Bar/",
        "/",
        "",
    ];
    for key in wrong {
        assert_eq!(ui.get(key), None, "{key:?}");
    }
}

#[test]
fn a_name_may_have_a_slash_of_its_own() {
    let mut chip = frame("Chip/Gold", [0.0, 0.0, 100.0, 40.0]);
    chip.children = vec![text("Cost", "5")];
    let mut row = frame("Row", [0.0, 0.0, 100.0, 40.0]);
    row.children = vec![chip];
    let mut app = app(1080, 2400);
    let ui = spawn(&mut app, screen(vec![row]));
    let chip = ui.by_name["Chip/Gold"];
    assert_eq!(ui.get("Chip/Gold"), Some(chip));
    assert_eq!(ui.get("Row/Chip/Gold"), Some(chip));
    assert_eq!(words(&app, &ui, "Row/Chip/Gold/Cost"), ["5"]);
    assert_eq!(ui.get("Gold/Cost"), None);
}

#[test]
fn a_bind_goes_before_a_path() {
    let mut tree = result();
    let total = bound(text("Total", "40"), "Enemy/Bar/Value");
    tree.root.children.push(total);
    let mut app = app(1080, 2400);
    let ui = spawn(&mut app, tree);
    assert_eq!(words(&app, &ui, "Enemy/Bar/Value"), ["40"]);
}

#[test]
fn a_path_writes_and_hides_its_own_nodes_alone() {
    let mut app = app(1080, 2400);
    let ui = spawn(&mut app, result());
    let game = ui.clone();
    let give = move |mut texts: Query<&mut UiText>, mut nodes: Query<&mut Node>| {
        [
            game.set_bound_text("Enemy/Bar/Value", "0", &mut texts),
            game.set_bound_visible("Ours/Bar", false, &mut nodes),
            game.set_bound_text("Theirs/Bar/Value", "0", &mut texts),
            game.set_bound_visible("Popup/Bar", false, &mut nodes),
        ]
    };
    let found = app.world_mut().run_system_once(give).expect("a system");
    assert_eq!(found, [true, true, false, false]);
    assert_eq!(words(&app, &ui, "Value"), ["0", "20", "30"]);
    let bars = ui.all("Bar").map(|bar| get::<Node>(&app, bar).display);
    assert_eq!(bars.collect::<Vec<_>>(), [Display::Flex, Display::None]);
}
