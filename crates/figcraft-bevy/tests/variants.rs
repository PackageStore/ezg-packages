//! Component sets: one variant shows, the state picks it.

mod common;

use bevy::camera::CameraUpdateSystems;
use bevy::ecs::schedule::SingleThreadedExecutor;
use bevy::prelude::*;
use bevy::ui::{UiStack, UiSystems};
use common::sets::{self, Game};
use common::*;
use figcraft_bevy::schema::*;
use figcraft_bevy::{SpawnedUi, UiVariantHost, UiVariantState, spawn_ui_tree};

fn variant(props: &[(&str, &str)], width: f32) -> UiVariant {
    let name: Vec<String> = props
        .iter()
        .map(|(key, value)| format!("{key}={value}"))
        .collect();
    let name = name.join(", ");
    let mut root = frame(&name, [0.0, 0.0, width, 40.0]);
    root.children = vec![text("Label", &name)];
    UiVariant {
        id: name.clone(),
        name,
        props: props
            .iter()
            .map(|(key, value)| (key.to_string(), value.to_string()))
            .collect(),
        root,
    }
}

fn set(variants: Vec<UiVariant>) -> UiTree {
    let mut tree = component(frame("Btn-Surge", [0.0, 0.0, 100.0, 40.0]));
    tree.kind = UiTreeKind::ComponentSet;
    tree.variants = variants;
    tree
}

fn shown(app: &App, host: Entity) -> Vec<String> {
    let variants = get::<Children>(app, host).iter();
    let shown = variants.filter(|root| get::<Node>(app, *root).display != Display::None);
    shown
        .map(|root| get::<Name>(app, root).to_string())
        .collect()
}

fn switch(app: &mut App, ui: &SpawnedUi, state: &str) {
    app.world_mut()
        .entity_mut(ui.root)
        .insert(UiVariantState::from(state));
    app.update();
}

#[test]
fn the_state_picks_the_variant() {
    let mut app = app(1080, 2400);
    let states = [("Ready", 100.0), ("Banked", 120.0), ("Cooldown", 140.0)];
    let variants = states.map(|(state, width)| variant(&[("State", state)], width));
    let ui = spawn(&mut app, set(variants.into()));
    assert_eq!(shown(&app, ui.root), ["State=Ready"]);

    switch(&mut app, &ui, "Cooldown");
    assert_eq!(shown(&app, ui.root), ["State=Cooldown"]);
    assert_eq!(place(&app, ui.root)[2], 140.0, "the host takes its size");
    let root = get::<UiVariantHost>(&app, ui.root).shown();
    assert_eq!(root, Some(ui.by_name["State=Cooldown"]));

    switch(&mut app, &ui, "State=Banked");
    assert_eq!(shown(&app, ui.root), ["State=Banked"]);
    switch(&mut app, &ui, "Nonsense");
    assert_eq!(shown(&app, ui.root), ["State=Banked"], "it stays");
}

#[test]
fn a_state_keeps_the_properties_it_does_not_name() {
    let mut app = app(1080, 2400);
    let variants = [
        ("Foe", "Full"),
        ("Foe", "Low"),
        ("Ally", "Full"),
        ("Ally", "Low"),
    ];
    let variants = variants.map(|(kind, hp)| variant(&[("Type", kind), ("HP", hp)], 100.0));
    let ui = spawn(&mut app, set(variants.into()));
    switch(&mut app, &ui, "Ally");
    assert_eq!(shown(&app, ui.root), ["Type=Ally, HP=Full"]);
    switch(&mut app, &ui, "HP=Low");
    assert_eq!(shown(&app, ui.root), ["Type=Ally, HP=Low"]);
    switch(&mut app, &ui, "Type=Foe, HP=Full");
    assert_eq!(shown(&app, ui.root), ["Type=Foe, HP=Full"]);
}

#[test]
fn a_host_in_a_screen_shows_its_visible_variant() {
    let mut host = frame("Btn-Surge", [100.0, 200.0, 100.0, 40.0]);
    host.node_kind = UiNodeKind::ComponentVariantHost;
    let states = ["Ready", "Surge"].map(|state| variant(&[("State", state)], 100.0).root);
    host.children = states.into();
    host.children[0].visible = false;
    let mut app = app(1080, 2400);
    let ui = spawn(&mut app, screen(vec![host]));
    let host = ui.by_name["Btn-Surge"];
    assert_eq!(shown(&app, host), ["State=Surge"]);
    assert_eq!(place(&app, host), [100.0, 200.0, 100.0, 40.0]);
    assert_eq!(
        place(&app, ui.by_name["State=Surge"]),
        [100.0, 200.0, 100.0, 40.0]
    );
    assert_eq!(ui.all("Label").count(), 2, "both labels take live words");
}

/// The nodes from the lowest to the topmost.
fn stack(app: &App) -> Vec<Entity> {
    app.world().resource::<UiStack>().uinodes.clone()
}

/// Has Bevy stack the nodes as early as it may: before a system of the game that reads the stack. On
/// one thread the order is the same in every run.
fn stack_early(app: &mut App) {
    let read = |_: Res<UiStack>| {};
    let early = read.after(UiSystems::Stack).before(CameraUpdateSystems);
    app.add_systems(PostUpdate, early);
    let mut schedules = app.world_mut().resource_mut::<Schedules>();
    let update = schedules.get_mut(PostUpdate).expect("a schedule");
    update.set_executor(SingleThreadedExecutor::new());
}

#[test]
fn a_late_variant_lies_in_its_place_from_its_first_frame() {
    let ready = sets::variant("Ready", Vec::new());
    let glow = frame("Glow", [0.0, 0.0, 20.0, 20.0]);
    let surge = sets::variant("Surge", vec![text("Label", "Go"), glow]);
    let set = sets::set("Btn", vec![ready.clone(), surge]);
    let host = sets::host("Btn", "btn.ui.json", ready);
    let sign = frame("Sign", [100.0, 200.0, 40.0, 40.0]);
    let mut game = Game::new(vec![host, sign], vec![("btn.ui.json", set)]);
    stack_early(&mut game.app);
    let screen = game.screen.clone();
    let ui = game.run(move |mut commands: Commands| {
        let ui = spawn_ui_tree(&mut commands, &screen);
        ui.insert_bound("Glow", GlobalZIndex(1), &mut commands);
        ui
    });
    game.app.update();

    let state = UiVariantState::from("Surge");
    let host = ui.by_name["Btn"];
    game.app.world_mut().entity_mut(host).insert(state);
    game.app.update();
    let first = stack(&game.app);
    let height = |name: &str| {
        let node = ui.get(name).expect("a node");
        first.iter().position(|it| *it == node)
    };
    let heights = ["Btn", "State=Surge", "Label", "Sign", "Glow"].map(height);
    assert!(heights.iter().all(Option::is_some), "{heights:?}");
    assert!(heights.is_sorted(), "{heights:?}");
    game.app.update();
    assert_eq!(stack(&game.app), first, "nothing moves in the next frame");
}
