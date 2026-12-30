//! Hosts that hold the variant they show and take the others from the file of their set.

mod common;

use std::time::Duration;

use bevy::ecs::system::RunSystemOnce;
use bevy::prelude::*;
use common::sets::{load, run_until};
use common::*;
use figcraft_bevy::schema::*;
use figcraft_bevy::{
    SpawnedUi, UiOpacity, UiText, UiTreeAsset, UiVariantHost, UiVariantState, spawn_ui_tree,
};

const SCREEN: &str = "ui/screen.ui.json";
const SET: &str = "ui/btn.ui.json";

fn variant(state: &str, children: Vec<UiNode>) -> UiNode {
    let mut root = frame(&format!("State={state}"), [0.0, 0.0, 200.0, 80.0]);
    root.fills = vec![solid(RED)];
    root.children = children;
    root
}

/// A host over the whole width that shows `Ready`.
fn host(name: &str) -> UiNode {
    let constraints = Constraints {
        horizontal: HConstraint::LeftRight,
        ..default()
    };
    let mut host = pinned(name, [100.0, 200.0, 880.0, 80.0], constraints);
    host.node_kind = UiNodeKind::ComponentVariantHost;
    host.component_set_path = Some("btn.ui.json".into());
    host.children = vec![variant("Ready", vec![text("Label", "Go")])];
    host
}

/// `Cooldown` has a picture that is not there and holds a button of its own set.
fn set() -> UiTree {
    let mut coin = frame("Coin", [0.0, 0.0, 20.0, 20.0]);
    coin.fills = vec![image("img/missing.png", default())];
    let timer = bound(text("Seconds", "0"), "timer");
    let roots = [
        variant("Ready", vec![text("Label", "Go")]),
        variant(
            "Cooldown",
            vec![text("Label", "Wait"), timer, coin, host("Inner")],
        ),
    ];
    let mut set = component(host("Btn"));
    set.root.children = Vec::new();
    set.kind = UiTreeKind::ComponentSet;
    set.variants = roots
        .map(|root| UiVariant {
            id: root.name.clone(),
            name: root.name.clone(),
            props: variant_props(&root.name),
            root,
        })
        .into();
    set
}

fn is_asked_for(app: &App, path: &'static str) -> bool {
    let server = app.world().resource::<AssetServer>();
    server.get_handle::<UiTreeAsset>(path).is_some()
}

/// The screen with a host, spawned from its file.
fn show(set: Option<UiTree>) -> (App, SpawnedUi) {
    let mut files = vec![(SCREEN, json(&screen(vec![host("Btn")])))];
    files.extend(set.map(|set| (SET, json(&set))));
    show_files(files)
}

fn show_files(files: Vec<(&str, Vec<u8>)>) -> (App, SpawnedUi) {
    let mut app = app_with_files(files);
    let handle = load(&mut app, SCREEN);
    let trees = app.world().resource::<Assets<UiTreeAsset>>();
    let asset = trees.get(&handle).expect("a tree").clone();
    let ui = spawn_ui_tree(&mut app.world_mut().commands(), &asset);
    app.update();
    (app, ui)
}

fn ask(app: &mut App, host: Entity, state: &str) {
    let state = UiVariantState::from(state);
    app.world_mut().entity_mut(host).insert(state);
    app.update();
}

/// Names of the variants that show, and how many are here.
fn variants(app: &App, host: Entity) -> (Vec<String>, usize) {
    let all = get::<Children>(app, host);
    let shown = all.iter().filter(|root| is_shown(app, *root));
    let shown = shown.map(|root| get::<Name>(app, root).to_string());
    (shown.collect(), all.len())
}

fn is_shown(app: &App, entity: Entity) -> bool {
    get::<Node>(app, entity).display != Display::None
}

fn wait_for(app: &mut App, host: Entity, name: &str) {
    run_until(app, |app| variants(app, host).0 == [name]);
}

#[test]
fn a_variant_spawns_when_it_first_shows() {
    let (mut app, ui) = show(Some(set()));
    let btn = ui.by_name["Btn"];
    assert_eq!(variants(&app, btn), (vec!["State=Ready".into()], 1));
    assert!(!is_asked_for(&app, SET), "no state, no file");
    assert_eq!(ui.get("timer"), None);

    ask(&mut app, btn, "Cooldown");
    let shown = variants(&app, btn).0;
    assert_eq!(
        shown.len(),
        1,
        "the old one stays until the new one is here"
    );
    wait_for(&mut app, btn, "State=Cooldown");
    let cooldown = get::<UiVariantHost>(&app, btn).shown().expect("a variant");
    assert_eq!(place(&app, cooldown), [100.0, 200.0, 880.0, 80.0]);
    assert!(ui.get("timer").is_some());
    assert_eq!(ui.all("Label").count(), 3, "with the one of the inner host");

    ask(&mut app, btn, "State=Ready");
    assert_eq!(variants(&app, btn), (vec!["State=Ready".into()], 2));
    ask(&mut app, btn, "State=Cooldown");
    assert_eq!(variants(&app, btn), (vec!["State=Cooldown".into()], 2));
}

#[test]
fn a_loaded_file_shows_at_once() {
    let (mut app, ui) = show(Some(set()));
    let _set = load(&mut app, SET);
    let btn = ui.by_name["Btn"];
    let is_settled = |app: &App| {
        let server = app.world().resource::<AssetServer>();
        let state = server.recursive_dependency_load_state(&_set);
        !state.is_loading()
    };
    run_until(&mut app, is_settled);
    ask(&mut app, btn, "Cooldown");
    assert_eq!(variants(&app, btn), (vec!["State=Cooldown".into()], 2));
}

#[test]
fn a_late_variant_has_what_the_game_gave() {
    let (mut app, ui) = show(Some(set()));
    let btn = ui.by_name["Btn"];
    let words = ui.clone();
    let write = move |mut texts: Query<&mut UiText>, mut nodes: Query<&mut Node>| {
        let found = words.set_bound_text("timer", "3 s", &mut texts);
        let label = words.set_bound_text("Label", "Tap", &mut texts);
        let coin = words.set_bound_visible("Coin", false, &mut nodes);
        (found, label, coin)
    };
    let found = app.world_mut().run_system_once(write).expect("a system");
    assert_eq!(found, (false, true, false), "only the label is here");
    app.world_mut().entity_mut(ui.root).insert(UiOpacity(0.5));

    ask(&mut app, btn, "Cooldown");
    wait_for(&mut app, btn, "State=Cooldown");
    let words = |key: &str| -> Vec<String> {
        let texts = ui.all(key).map(|it| get::<UiText>(&app, it));
        texts.map(|text| text.value.clone()).collect()
    };
    assert_eq!(words("timer"), ["3 s"]);
    assert_eq!(words("Label"), ["Tap"; 3]);
    assert!(!is_shown(&app, ui.get("Coin").expect("a coin")));
    let cooldown = get::<UiVariantHost>(&app, btn).shown().expect("a variant");
    assert_eq!(get::<BackgroundColor>(&app, cooldown).0.alpha(), 0.5);
}

/// Two cards with a button each.
fn cards() -> UiTree {
    let card = |name: &str, y: f32| {
        let mut card = frame(name, [0.0, y, 1080.0, 400.0]);
        card.children = vec![host("Btn")];
        card
    };
    screen(vec![card("Card-A", 0.0), card("Card-B", 400.0)])
}

#[test]
fn a_path_reaches_the_variants_of_its_host() {
    let files = vec![(SCREEN, json(&cards())), (SET, json(&set()))];
    let (mut app, ui) = show_files(files);
    assert_eq!(ui.all("Btn/Label").count(), 2);
    assert_eq!(ui.get("Card-B/Btn/Label"), ui.all("Label").nth(1));
    assert_eq!(ui.get("Btn/State=Ready/Label"), ui.get("Label"));
    assert_eq!(ui.get("Card-A/Label"), None, "a host is no variant");
    let game = ui.clone();
    let give = move |mut texts: Query<&mut UiText>, mut nodes: Query<&mut Node>| {
        game.set_bound_text("Label", "All", &mut texts);
        game.set_bound_text("Card-B/Btn/Label", "B", &mut texts);
        game.set_bound_text("Btn/Inner/Label", "In", &mut texts);
        game.set_bound_text("Card-A/Btn/Seconds", "3 s", &mut texts);
        game.set_bound_visible("Card-A/Btn/Coin", false, &mut nodes);
    };
    app.world_mut().run_system_once(give).expect("a system");

    for card in ["Card-A", "Card-B"] {
        let btn = ui.get(&format!("{card}/Btn")).expect("a button");
        ask(&mut app, btn, "Cooldown");
        wait_for(&mut app, btn, "State=Cooldown");
    }
    let words = |key: &str| -> Vec<String> {
        let texts = ui.all(key).map(|it| get::<UiText>(&app, it));
        texts.map(|text| text.value.clone()).collect()
    };
    assert_eq!(words("Card-A/Btn/Label"), ["All"; 2], "both variants");
    assert_eq!(words("Card-B/Btn/Label"), ["B"; 2]);
    assert_eq!(words("Card-B/Btn/State=Cooldown/Label"), ["B"]);
    assert_eq!(words("Card-A/Btn/Inner/Label"), ["In"]);
    assert_eq!(words("Card-A/Btn/Seconds"), ["3 s"]);
    assert_eq!(words("Card-B/Btn/Seconds"), ["0"]);
    let is_coin_shown = |card: &str| {
        let coin = ui.get(&format!("{card}/Btn/Coin"));
        is_shown(&app, coin.expect("a coin"))
    };
    assert!(!is_coin_shown("Card-A") && is_coin_shown("Card-B"));
}

#[test]
fn a_host_in_a_late_variant_keeps_the_whole_path() {
    let (mut app, ui) = show(Some(set()));
    ask(&mut app, ui.by_name["Btn"], "Cooldown");
    wait_for(&mut app, ui.by_name["Btn"], "State=Cooldown");
    let inner = ui.get("Screen/Btn/Inner").expect("a host");
    let game = ui.clone();
    let give = move |mut texts: Query<&mut UiText>| {
        game.set_bound_text("Screen/Btn/Inner/Seconds", "9 s", &mut texts)
    };
    let found = app.world_mut().run_system_once(give).expect("a system");
    assert!(!found, "it has not shown yet");
    ask(&mut app, inner, "Cooldown");
    wait_for(&mut app, inner, "State=Cooldown");
    let seconds = ui.all("Seconds").map(|it| get::<UiText>(&app, it));
    let seconds: Vec<_> = seconds.map(|text| text.value.as_str()).collect();
    assert_eq!(seconds, ["0", "9 s"]);
    assert_eq!(ui.get("Btn/Inner/Seconds"), ui.all("Seconds").nth(1));
}

#[test]
fn the_last_of_two_keys_counts_in_a_late_variant_too() {
    let (mut app, ui) = show(Some(set()));
    let game = ui.clone();
    let give = move |mut texts: Query<&mut UiText>| {
        for (key, words) in [("Btn/Label", "Go"), ("Label", "Tap"), ("Btn/Label", "Go")] {
            game.set_bound_text(key, words, &mut texts);
        }
    };
    app.world_mut().run_system_once(give).expect("a system");
    let btn = ui.by_name["Btn"];
    ask(&mut app, btn, "Cooldown");
    wait_for(&mut app, btn, "State=Cooldown");
    let labels = ui.all("Btn/Label").map(|it| get::<UiText>(&app, it));
    let labels: Vec<_> = labels.map(|text| text.value.as_str()).collect();
    assert_eq!(labels, ["Go"; 2]);
}

#[test]
fn without_its_file_a_host_stays_as_it_is() {
    let (mut app, ui) = show(None);
    let btn = ui.by_name["Btn"];
    ask(&mut app, btn, "Cooldown");
    for _ in 0..50 {
        app.update();
        std::thread::sleep(Duration::from_millis(1));
    }
    assert_eq!(variants(&app, btn), (vec!["State=Ready".into()], 1));
}

#[test]
fn every_variant_takes_the_size_of_a_resized_host() {
    let sized = |name: &str, resized: [bool; 2]| {
        let mut host = host(name);
        host.layout = LayoutSpec::absolute(rect([100.0, 200.0, 300.0, 120.0]), default());
        host.resized = resized;
        host
    };
    let hosts = vec![
        sized("Resized", [true; 2]),
        sized("Wide", [true, false]),
        sized("Plain", [false; 2]),
    ];
    let files = vec![(SCREEN, json(&screen(hosts))), (SET, json(&set()))];
    let (mut app, ui) = show_files(files);
    let wanted = [
        ("Resized", [100.0, 200.0, 300.0, 120.0]),
        ("Wide", [100.0, 200.0, 300.0, 80.0]),
        ("Plain", [100.0, 200.0, 200.0, 80.0]),
    ];
    for (name, box_of_it) in wanted {
        let host = ui.by_name[name];
        ask(&mut app, host, "Cooldown");
        wait_for(&mut app, host, "State=Cooldown");
        app.update();
        let shown = get::<UiVariantHost>(&app, host).shown().expect("a variant");
        assert_eq!(place(&app, shown), box_of_it, "{name}");
    }
}
