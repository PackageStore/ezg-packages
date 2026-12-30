//! Arcs and rings on nodes.

mod common;

use std::f32::consts::{FRAC_PI_2, TAU};

use bevy::ecs::system::RunSystemOnce;
use bevy::prelude::*;
use common::sets::*;
use common::*;
use figcraft_bevy::schema::*;
use figcraft_bevy::{
    SpawnedUi, UiArc, UiDress, UiOpacity, UiTreeAsset, UiVariantState, spawn_ui_tree_with,
};

const PLUM: [f32; 4] = [0.16, 0.13, 0.25, 1.0];

/// A ring that shows two thirds of its turn.
fn ring(name: &str, linear_veil_ink: bool) -> UiNode {
    let mut node = frame(name, [10.0, 20.0, 100.0, 100.0]);
    node.fills = vec![FillSpec::Arc {
        arc: ArcSpec {
            start: -FRAC_PI_2,
            sweep: 2.0 * TAU / 3.0,
            inner_radius: 0.84,
        },
        srgb: PLUM,
        linear_veil_ink,
    }];
    node
}

fn card(children: Vec<UiNode>) -> UiTree {
    let mut card = frame("Card", [0.0, 0.0, 400.0, 200.0]);
    card.children = children;
    component(card)
}

fn turn(app: &mut App, ui: &SpawnedUi, key: &str, turns: [f32; 2]) -> bool {
    let (ui, key) = (ui.clone(), key.to_string());
    let system = move |mut arcs: Query<&mut UiArc>| ui.set_bound_arc_turns(&key, turns, &mut arcs);
    app.world_mut().run_system_once(system).expect("a system")
}

#[test]
fn an_arc_has_the_shape_and_the_colour_of_the_design() {
    let mut app = app(1080, 2400);
    let mut veil = ring("Veil", true);
    veil.opacity = 0.7;
    let ui = spawn(&mut app, card(vec![ring("Ring", false), veil]));
    let ring = ui.by_name["Ring"];
    let arc = get::<UiArc>(&app, ring);
    assert_eq!((arc.start, arc.inner_radius), (-FRAC_PI_2, 0.84));
    assert_eq!(arc.color.to_srgba(), Srgba::from_f32_array(PLUM));
    assert_eq!(place(&app, ring), [10.0, 20.0, 100.0, 100.0]);
    assert!(app.world().get::<ImageNode>(ring).is_none(), "no picture");

    let veil = get::<UiArc>(&app, ui.by_name["Veil"]).color;
    let wanted = veil_linear_rgba([PLUM[0], PLUM[1], PLUM[2]], 0.7);
    assert_eq!(veil.to_linear().to_f32_array(), wanted);
}

#[test]
fn an_arc_from_code_is_a_white_slice() {
    let arc = UiArc::from_turns(0.25, 0.5);
    assert_eq!((arc.start, arc.sweep), (0.0, 0.25 * TAU));
    assert_eq!((arc.inner_radius, arc.color), (0.0, Color::WHITE));
}

#[test]
fn a_game_turns_every_arc_of_a_key() {
    let mut app = app(1080, 2400);
    let rings = vec![
        ring("Left", false),
        ring("Left", false),
        ring("Gold", false),
    ];
    let ui = spawn(&mut app, card(rings));
    assert!(turn(&mut app, &ui, "Left", [0.25, 0.75]));
    for left in ui.all("Left") {
        let arc = get::<UiArc>(&app, left);
        assert_eq!((arc.start, arc.sweep), (0.0, 0.5 * TAU));
        assert_eq!(arc.inner_radius, 0.84, "the hole of the design");
        assert_eq!(arc.color.to_srgba(), Srgba::from_f32_array(PLUM));
    }
    let gold = get::<UiArc>(&app, ui.by_name["Gold"]);
    assert_eq!(gold.sweep, 2.0 * TAU / 3.0, "of another key");
    assert!(!turn(&mut app, &ui, "Card", [0.0, 1.0]), "no arc");
}

#[test]
fn the_same_turns_change_nothing() {
    let mut app = app(1080, 2400);
    let ui = spawn(&mut app, card(vec![ring("Left", false)]));
    let left = ui.by_name["Left"];
    let mut changed = |turns: [f32; 2]| {
        turn(&mut app, &ui, "Left", turns);
        let arc = app.world().entity(left).get_ref::<UiArc>();
        let is_changed = arc.expect("an arc").is_changed();
        app.world_mut().clear_trackers();
        is_changed
    };
    assert!(changed([0.0, 0.5]));
    assert!(!changed([0.0, 0.5]));
    assert!(changed([0.0, 0.6]));
}

#[test]
fn an_arc_fades_with_its_tree_and_comes_back() {
    let mut app = app(1080, 2400);
    let ui = spawn(&mut app, card(vec![ring("Left", false)]));
    for opacity in [0.5, 0.0, 1.0] {
        app.world_mut()
            .entity_mut(ui.root)
            .insert(UiOpacity(opacity));
        app.update();
        turn(&mut app, &ui, "Left", [0.0, 0.5 * opacity]);
        app.update();
        let arc = get::<UiArc>(&app, ui.by_name["Left"]);
        assert_eq!(arc.color.alpha(), opacity);
    }
}

#[test]
fn a_smaller_copy_keeps_the_share_of_the_hole() {
    let mut app = app(1080, 2400);
    let asset = asset(card(vec![ring("Left", false)]));
    let slot = component(frame("Slot", [0.0, 0.0, 50.0, 50.0]));
    let ui = spawn(&mut app, slot);
    let part = Some("Left");
    ui.set_bound_subtree("Slot", &asset, part, &mut app.world_mut().commands());
    app.update();
    let left = ui.get("Left").expect("the ring");
    assert_eq!(place(&app, left)[2..], [50.0, 50.0]);
    assert_eq!(get::<UiArc>(&app, left).inner_radius, 0.84);
}

fn asset(tree: UiTree) -> UiTreeAsset {
    UiTreeAsset {
        tree,
        images: default(),
        sets: default(),
    }
}

/// `Skill` with a ring in each of its variants, and an empty `Slot`. The design file shows `A`.
fn skill() -> Game {
    let root = |state: &str| variant(state, vec![ring("Cooldown", false)]);
    let roots = ["A", "B", "C"].map(root).into();
    let sets = vec![("skill.ui.json", set("Skill", roots))];
    let slot = frame("Slot", [0.0, 0.0, 50.0, 50.0]);
    let screen = vec![host("Skill", "skill.ui.json", root("A")), slot];
    Game::new(screen, sets)
}

fn spawn_dressed(game: &mut Game, dress: UiDress) -> SpawnedUi {
    let screen = game.screen.clone();
    game.run(
        move |mut commands: Commands, trees: Res<Assets<UiTreeAsset>>| {
            spawn_ui_tree_with(&mut commands, &screen, &trees, &dress)
        },
    )
}

fn show(game: &mut Game, ui: &SpawnedUi, state: &'static str) {
    let ui = ui.clone();
    let found = game.run(move |mut states: Query<&mut UiVariantState>| {
        ui.set_bound_state("Skill", state, &mut states)
    });
    assert!(found);
    game.app.update();
}

fn assert_turned(game: &Game, ui: &SpawnedUi, key: &str, [from, to]: [f32; 2]) {
    let arc = get::<UiArc>(&game.app, ui.get(key).expect(key));
    let mut wanted = arc.arc;
    wanted.set_turns(from, to);
    assert_eq!(arc.arc, wanted, "{key}");
    assert_eq!(arc.inner_radius, 0.84, "the hole of the design");
}

#[test]
fn a_dress_turns_arcs_from_the_first_frame_and_in_later_variants() {
    let mut game = skill();
    let mut dress = UiDress::default();
    let turns = [0.25, 0.75];
    dress.state("Skill", "B").arc_turns("Skill/Cooldown", turns);
    let ui = spawn_dressed(&mut game, dress);
    assert_eq!(ui.all("Cooldown").count(), 1, "before the first frame");
    assert_turned(&game, &ui, "State=B/Cooldown", turns);
    show(&mut game, &ui, "C");
    assert_turned(&game, &ui, "State=C/Cooldown", turns);
}

#[test]
fn a_later_variant_has_the_last_turns_of_the_game() {
    let mut game = skill();
    let mut dress = UiDress::default();
    dress.arc_turns("Cooldown", [0.0, 1.0]);
    let ui = spawn_dressed(&mut game, dress);
    for (state, turns) in [("B", [0.0, 0.5]), ("C", [0.5, 0.6])] {
        assert!(turn(&mut game.app, &ui, "Cooldown", turns));
        show(&mut game, &ui, state);
        for cooldown in ["State=A/Cooldown", &format!("State={state}/Cooldown")] {
            assert_turned(&game, &ui, cooldown, turns);
        }
    }
}

#[test]
fn a_swapped_part_has_the_turns_of_the_game() {
    let icon = asset(card(vec![ring("Ring", false)]));
    let turns = [0.0, 0.3];
    let mut game = skill();
    let mut dress = UiDress::default();
    dress.instance("Slot", &icon).arc_turns("Card/Ring", turns);
    let ui = spawn_dressed(&mut game, dress);
    assert_turned(&game, &ui, "Slot/Card/Ring", turns);

    let ui = spawn_dressed(&mut game, UiDress::default());
    assert!(!turn(&mut game.app, &ui, "Ring", turns), "none yet");
    for (part, key) in [(None, "Slot/Card/Ring"), (Some("Ring"), "Slot/Ring")] {
        let (late, icon) = (ui.clone(), icon.clone());
        let found = game.run(move |mut commands: Commands| {
            late.set_bound_subtree("Slot", &icon, part, &mut commands)
        });
        assert!(found);
        assert_turned(&game, &ui, key, turns);
    }
}

#[test]
fn a_part_in_an_arc_leaves_nothing_of_the_arc() {
    let icon = asset(card(vec![ring("Inner", false)]));
    for (part, inner) in [(None, "Ring/Card/Inner"), (Some("Inner"), "Ring/Inner")] {
        let mut app = app(1080, 2400);
        let plain = frame("Plain", [10.0, 20.0, 100.0, 100.0]);
        let ui = spawn(&mut app, card(vec![ring("Ring", false), plain]));
        for key in ["Ring", "Plain"] {
            let mut commands = app.world_mut().commands();
            assert!(ui.set_bound_subtree(key, &icon, part, &mut commands));
        }
        app.update();
        let nodes = ["Ring", "Plain"].map(|key| app.world().entity(ui.by_name[key]));
        assert!(!nodes[0].contains::<UiArc>(), "{part:?}");
        let [ring, plain] = nodes.map(|node| node.archetype().id());
        assert_eq!(ring, plain, "{part:?}: the material of the arc is left");
        let inner = ui.get(inner).expect("the arc of the part");
        assert_eq!(get::<UiArc>(&app, inner).inner_radius, 0.84);
    }
}
