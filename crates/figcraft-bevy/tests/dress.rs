//! What a tree has before it spawns, and overlays of some layers.

mod common;
#[path = "dress/names.rs"]
mod names;

use bevy::prelude::*;
use common::sets::*;
use common::*;
use figcraft_bevy::schema::*;
use figcraft_bevy::{
    SpawnedUi, UiDress, UiText, UiTreeAsset, UiVariantState, spawn_ui_overlay_layers,
    spawn_ui_overlay_layers_with, spawn_ui_overlay_with, spawn_ui_subtree_with, spawn_ui_tree_with,
};

/// `Outer` in a screen; its `B` holds an `Inner`. The design file shows `A` of both.
fn game() -> Game {
    let inner = |name: &str| {
        host(
            name,
            "inner.ui.json",
            variant("A", vec![only("OnlyInInnerA")]),
        )
    };
    let outer_a = || variant("A", vec![only("OnlyInOuterA")]);
    let outer = set(
        "Outer",
        vec![
            outer_a(),
            variant("B", vec![only("OnlyInOuterB"), inner("Inner")]),
        ],
    );
    let inners = set(
        "Inner",
        vec![
            variant("A", vec![only("OnlyInInnerA")]),
            variant("B", vec![only("OnlyInInnerB"), text("Label", "Go")]),
        ],
    );
    let sets = vec![("outer.ui.json", outer), ("inner.ui.json", inners)];
    let screen = vec![host("Outer", "outer.ui.json", outer_a())];
    Game::new(screen, sets)
}

fn only(name: &str) -> UiNode {
    frame(name, [0.0, 0.0, 10.0, 10.0])
}

/// Spawns the screen in a system of the game. The names are those `get` finds before it returns.
fn spawn_dressed(
    game: &mut Game,
    dress: UiDress,
    names: &[&'static str],
) -> (SpawnedUi, Vec<bool>) {
    let screen = game.screen.clone();
    let names = names.to_vec();
    game.run(
        move |mut commands: Commands, trees: Res<Assets<UiTreeAsset>>| {
            let ui = spawn_ui_tree_with(&mut commands, &screen, &trees, &dress);
            let found = names.iter().map(|name| ui.get(name).is_some()).collect();
            (ui, found)
        },
    )
}

#[test]
fn a_dressed_tree_spawns_the_variants_it_shows_alone() {
    let mut game = game();
    let mut dress = UiDress::default();
    dress
        .state("Outer", "B")
        .state("Outer/Inner", "State=B")
        .text("Label", "Tap");
    let names = [
        "OnlyInOuterB",
        "OnlyInInnerB",
        "OnlyInOuterA",
        "OnlyInInnerA",
    ];
    let (ui, found) = spawn_dressed(&mut game, dress, &names);
    assert_eq!(found, [true, true, false, false], "before the commands ran");

    let hosts = ["Outer", "Outer/Inner"].map(|key| ui.get(key).expect("a host"));
    let label = ui.get("Label").expect("a label");
    for is_later in [false, true] {
        assert_eq!(hosts.map(|host| game.shown(host)), ["State=B"; 2]);
        assert_eq!(game.count("State=A"), 0, "no sample, {is_later}");
        assert_eq!(game.count("State=B"), 2);
        assert_eq!(get::<UiText>(&game.app, label).value, "Tap");
        game.app.update();
    }

    let late = ui.clone();
    let give = move |mut states: Query<&mut UiVariantState>| {
        late.set_bound_state("Outer/Inner", "A", &mut states)
    };
    assert!(game.run(give));
    game.app.update();
    assert_eq!(game.shown(hosts[1]), "State=A", "the file brings it back");
    assert!(ui.get("OnlyInInnerA").is_some());
}

#[test]
fn a_dress_waits_for_a_set_that_is_not_here() {
    let mut game = game();
    let screen = game.screen.clone();
    let mut dress = UiDress::default();
    dress.state("Outer", "B").state("Inner", "B");
    let no_trees = Assets::<UiTreeAsset>::default();
    let ui = game.run(move |mut commands: Commands| {
        spawn_ui_tree_with(&mut commands, &screen, &no_trees, &dress)
    });
    let outer = ui.get("Outer").expect("a host");
    assert_eq!(game.shown(outer), "State=A");
    game.app.update();
    assert_eq!(game.shown(outer), "State=B");
    assert!(ui.get("OnlyInInnerB").is_some(), "in the same frame");
}

#[test]
fn the_sample_keeps_its_own_words_when_the_state_names_it() {
    let sample = variant("Ready", vec![text("Label", "PLAY")]);
    let roots = vec![
        variant("Ready", vec![text("Label", "Go")]),
        variant("Off", vec![]),
    ];
    let sets = vec![("btn.ui.json", set("Btn", roots))];
    let mut game = Game::new(vec![host("Btn", "btn.ui.json", sample)], sets);
    let mut dress = UiDress::default();
    dress.state("Btn", "Ready");
    let (ui, _) = spawn_dressed(&mut game, dress, &[]);
    let label = ui.get("Btn/Label").expect("a label");
    assert_eq!(get::<UiText>(&game.app, label).value, "PLAY");
}

#[test]
fn variants_without_a_file_all_stay() {
    let mut btn = host("Btn", "", variant("A", vec![only("OnlyInA")]));
    btn.component_set_path = None;
    let mut hidden = variant("B", vec![only("OnlyInB")]);
    hidden.visible = false;
    btn.children.push(hidden);
    let mut game = Game::new(vec![btn], vec![]);
    let mut dress = UiDress::default();
    dress.state("Btn", "B");
    let (ui, _) = spawn_dressed(&mut game, dress, &[]);
    let btn = ui.get("Btn").expect("a host");
    assert_eq!(game.shown(btn), "State=B");
    game.app
        .world_mut()
        .entity_mut(btn)
        .insert(UiVariantState::from("A"));
    game.app.update();
    assert_eq!(game.shown(btn), "State=A");
}

#[test]
fn a_set_that_holds_itself_ends() {
    let sample = || variant("A", vec![]);
    let roots = vec![
        sample(),
        variant("B", vec![host("Btn", "btn.ui.json", sample())]),
    ];
    let sets = vec![("btn.ui.json", set("Btn", roots))];
    let mut game = Game::new(vec![host("Btn", "btn.ui.json", sample())], sets);
    let mut dress = UiDress::default();
    dress.state("Btn", "B");
    let (ui, _) = spawn_dressed(&mut game, dress, &[]);
    for _ in 0..3 {
        let late = ui.clone();
        game.run(move |mut states: Query<&mut UiVariantState>| {
            late.set_bound_state("Btn", "B", &mut states)
        });
        game.app.update();
        assert_eq!((game.count("State=B"), game.count("Btn")), (1, 2));
    }
}

#[test]
fn a_bind_wins_over_a_name_in_a_dress_too() {
    let bound = bound(text("Price", "1"), "Cost");
    let mut game = Game::new(vec![text("Cost", "2"), bound], vec![]);
    let mut dress = UiDress::default();
    dress.text("Cost", "9").visible("Price", false);
    let (ui, _) = spawn_dressed(&mut game, dress, &[]);
    let words = ["Cost", "Price"].map(|name| ui.by_name[name]);
    let words = words.map(|it| get::<UiText>(&game.app, it).value.clone());
    assert_eq!(words, ["2", "9"]);
    let price = get::<Node>(&game.app, ui.by_name["Price"]);
    assert_eq!(price.display, Display::None);
}

#[test]
fn one_dress_serves_trees_that_go_their_own_ways() {
    let mut game = game();
    let mut dress = UiDress::default();
    dress.state("Outer", "B");
    let (one, _) = spawn_dressed(&mut game, dress.clone(), &[]);
    let (other, _) = spawn_dressed(&mut game, dress, &[]);
    game.run(move |mut states: Query<&mut UiVariantState>| {
        one.set_bound_state("Inner", "B", &mut states)
    });
    game.app.update();
    let inner = other.get("Inner").expect("a host");
    assert_eq!(game.shown(inner), "State=A");
}

/// A screen with a red ground, a map, a veil, a popup and a note for the designers.
fn layered() -> Vec<UiNode> {
    let mut popup = frame("Popup", [100.0, 300.0, 800.0, 600.0]);
    popup.children = vec![text("Title", "TITLE")];
    let mut note = frame("Veil", [0.0, 0.0, 10.0, 10.0]);
    note.bind = Some(BindSpec {
        role: Some(BindSpec::ROLE_PLACEHOLDER.into()),
        ..default()
    });
    let mut map = frame("Map", [0.0, 0.0, 1080.0, 2400.0]);
    map.children = vec![frame("Veil", [0.0, 0.0, 50.0, 50.0])];
    let veil = frame("Veil", [0.0, 0.0, 1080.0, 2400.0]);
    vec![
        map,
        note,
        veil,
        bound(popup, "popup"),
        frame("Hud", [0.0; 4]),
    ]
}

#[test]
fn an_overlay_of_some_layers_leaves_out_the_others() {
    let mut game = Game::new(layered(), vec![]);
    game.screen.tree.root.fills = vec![solid(RED)];
    let screen = game.screen.clone();
    let names = |game: &App, ui: &SpawnedUi| -> Vec<String> {
        let layers = get::<Children>(game, ui.root).iter();
        layers.map(|it| get::<Name>(game, it).to_string()).collect()
    };
    let asset = screen.clone();
    let ui = game.run(move |mut commands: Commands| {
        spawn_ui_overlay_layers(&mut commands, &asset, &["Veil", "Popup"])
    });
    game.app.update();
    assert_eq!(names(&game.app, &ui), ["Veil", "Popup"]);
    assert_eq!((ui.get("Map"), ui.all("Veil").count()), (None, 1));
    let ground = get::<BackgroundColor>(&game.app, ui.root).0;
    assert!(ground.is_fully_transparent(), "the root is bare");
    let popup = ui.get("popup").expect("a popup");
    assert_eq!(place(&game.app, popup), [100.0, 300.0, 800.0, 600.0]);

    let ui = game.run(
        move |mut commands: Commands, trees: Res<Assets<UiTreeAsset>>| {
            let mut dress = UiDress::default();
            dress.text("popup/Title", "WON").text("Title", "LOST");
            let layers = vec![String::from("popup")];
            spawn_ui_overlay_layers_with(&mut commands, &screen, &layers, &trees, &dress)
        },
    );
    assert_eq!(names(&game.app, &ui), ["Popup"], "by bind");
    let title = ui.get("Title").expect("a title");
    assert_eq!(get::<UiText>(&game.app, title).value, "LOST");
}

#[test]
fn overlays_and_parts_take_a_dress() {
    let mut game = game();
    game.screen.tree.root.fills = vec![solid(RED)];
    let screen = game.screen.clone();
    let [whole, part] = game.run(
        move |mut commands: Commands, trees: Res<Assets<UiTreeAsset>>| {
            let mut dress = UiDress::default();
            dress.state("Outer", "B");
            let whole = spawn_ui_overlay_with(&mut commands, &screen, &trees, &dress);
            let part = spawn_ui_subtree_with(&mut commands, &screen, "Outer", &trees, &dress);
            [whole, part.expect("a part")]
        },
    );
    let ground = get::<BackgroundColor>(&game.app, whole.root).0;
    assert!(ground.is_fully_transparent());
    for ui in [whole, part] {
        assert!(ui.get("OnlyInOuterB").is_some());
        assert_eq!(ui.get("OnlyInOuterA"), None);
    }
}
