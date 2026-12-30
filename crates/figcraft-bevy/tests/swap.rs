//! Parts of other files that stand in the nodes of a tree.

mod common;

use bevy::prelude::*;
use common::sets::*;
use common::*;
use figcraft_bevy::schema::*;
use figcraft_bevy::{
    SpawnedUi, UiDress, UiOpacity, UiTreeAsset, UiVariantState, spawn_ui_tree, spawn_ui_tree_with,
};

fn asset(tree: UiTree) -> UiTreeAsset {
    UiTreeAsset {
        tree,
        images: default(),
        sets: default(),
    }
}

/// 40 × 73, as a component of its own.
fn emblem() -> UiTreeAsset {
    let mut root = frame("Emblem", [500.0, 700.0, 40.0, 73.0]);
    root.fills = vec![solid(INK)];
    asset(component(root))
}

/// 64 × 64 with a ring and a word, in a sheet.
fn icon() -> UiTreeAsset {
    let mut ring = frame("Ring", [8.0, 16.0, 40.0, 24.0]);
    ring.radii = CornerRadii::all(12.0);
    ring.fills = vec![solid(RED)];
    ring.stroke = Some(StrokeSpec {
        weight: 4.0,
        align: StrokeAlign::Inside,
        srgb: INK,
    });
    let mut word = text("Word", "II");
    word.layout = LayoutSpec::absolute(rect([8.0, 44.0, 40.0, 16.0]), default());
    let mut art = frame("Group-Art", [300.0, 20.0, 64.0, 64.0]);
    art.visible = false;
    art.children = vec![ring, word];
    let mut sheet = frame("Icon", [0.0, 0.0, 400.0, 100.0]);
    sheet.children = vec![art];
    asset(component(sheet))
}

/// A painted box with a label in it.
fn slot(name: &str, rect: [f32; 4]) -> UiNode {
    let mut slot = frame(name, rect);
    slot.fills = vec![solid(RED)];
    slot.stroke = Some(StrokeSpec {
        weight: 6.0,
        align: StrokeAlign::Inside,
        srgb: INK,
    });
    slot.children = vec![text("Old", "x")];
    slot
}

fn spawn_dressed(game: &mut Game, dress: UiDress) -> SpawnedUi {
    let screen = game.screen.clone();
    let ui = game.run(
        move |mut commands: Commands, trees: Res<Assets<UiTreeAsset>>| {
            spawn_ui_tree_with(&mut commands, &screen, &trees, &dress)
        },
    );
    game.app.update();
    ui
}

/// Puts `part` of `asset` into `key` as a game does.
fn put(
    game: &mut Game,
    ui: &SpawnedUi,
    key: &str,
    asset: &UiTreeAsset,
    part: Option<&str>,
) -> bool {
    let (ui, key, asset) = (ui.clone(), key.to_string(), asset.clone());
    let part = part.map(String::from);
    let found = game.run(move |mut commands: Commands| {
        ui.set_bound_subtree(&key, &asset, part.as_deref(), &mut commands)
    });
    game.app.update();
    found
}

fn assert_near(is: [f32; 4], wanted: [f32; 4]) {
    let far = is
        .iter()
        .zip(wanted)
        .map(|(is, wanted)| (is - wanted).abs());
    assert!(far.fold(0.0, f32::max) < 0.01, "{is:?} is not {wanted:?}");
}

/// Where the parts stand in slots at `[100, 200]` and `[300, 200]`.
fn assert_in_place(game: &Game, ui: &SpawnedUi) {
    let at = |key: &str| exact_place(&game.app, ui.get(key).expect(key));
    let scale = 70.0 / 73.0;
    let width = 40.0 * scale;
    assert_near(at("Emblem"), [135.0 - 0.5 * width, 200.0, width, 70.0]);
    assert_near(at("Group-Art"), [300.0, 200.0, 48.0, 48.0]);
    assert_near(at("Ring"), [306.0, 212.0, 30.0, 18.0]);
    assert_near(at("Word"), [306.0, 233.0, 30.0, 12.0]);
    let ring = get::<Node>(&game.app, ui.get("Ring").expect("a ring"));
    assert_eq!(ring.border, px(3).into());
    assert_eq!(ring.border_radius, BorderRadius::all(px(9)));
    let slots = ["Slot-A", "Slot-B"].map(|key| ui.get(key).expect("a slot"));
    assert_eq!(exact_place(&game.app, slots[0]), [100.0, 200.0, 70.0, 70.0]);
    assert_eq!(exact_place(&game.app, slots[1]), [300.0, 200.0, 48.0, 48.0]);
    for slot in slots {
        let ground = get::<BackgroundColor>(&game.app, slot).0;
        assert!(ground.is_fully_transparent(), "its own paint is gone");
        assert!(get::<BorderColor>(&game.app, slot).is_fully_transparent());
        assert_eq!(get::<Children>(&game.app, slot).len(), 1);
    }
    assert_eq!(ui.get("Old"), None);
}

fn slots() -> Vec<UiNode> {
    vec![
        slot("Slot-A", [100.0, 200.0, 70.0, 70.0]),
        slot("Slot-B", [300.0, 200.0, 48.0, 48.0]),
    ]
}

#[test]
fn a_dressed_slot_holds_a_part_as_large_as_fits() {
    let mut game = Game::new(slots(), vec![]);
    let mut dress = UiDress::default();
    dress
        .instance("Slot-A", &emblem())
        .subtree("Slot-B", &icon(), Some("Group-Art"));
    let ui = spawn_dressed(&mut game, dress);
    assert_in_place(&game, &ui);
}

#[test]
fn a_live_slot_changes_its_content() {
    let mut game = Game::new(slots(), vec![]);
    let ui = spawn_dressed(&mut game, UiDress::default());
    let slot = ui.get("Slot-A").expect("a slot");
    assert!(put(&mut game, &ui, "Slot-A", &icon(), None));
    assert!(put(&mut game, &ui, "Slot-A", &emblem(), None));
    assert!(put(&mut game, &ui, "Slot-B", &icon(), Some("Group-Art")));
    assert_eq!(ui.get("Slot-A"), Some(slot), "the node stays");
    assert_in_place(&game, &ui);
    assert_eq!(ui.all("Ring").count(), 1, "the first icon is gone");
    assert_eq!((game.count("Ring"), game.count("Old")), (1, 0));

    let emblem_node = ui.get("Emblem");
    assert!(put(&mut game, &ui, "Slot-A", &emblem(), None));
    assert_eq!(ui.get("Emblem"), emblem_node, "the same part stays");
    assert!(!put(&mut game, &ui, "Slot-A", &icon(), Some("Nothing")));
    assert!(!put(&mut game, &ui, "Slot-C", &icon(), None));
}

#[test]
fn a_part_goes_into_a_tree_that_is_on_its_way_and_into_none_that_is_gone() {
    let mut game = Game::new(slots(), vec![]);
    let screen = game.screen.clone();
    let (ui, is_found) = game.run(move |mut commands: Commands| {
        let ui = spawn_ui_tree(&mut commands, &screen);
        let is_found = ui.set_bound_instance("Slot-A", &emblem(), &mut commands);
        let is_found =
            is_found && ui.set_bound_subtree("Slot-B", &icon(), Some("Group-Art"), &mut commands);
        (ui, is_found)
    });
    game.app.update();
    assert!(is_found);
    assert_in_place(&game, &ui);
    game.app.world_mut().entity_mut(ui.root).despawn();
    assert!(!put(&mut game, &ui, "Slot-A", &icon(), None));
}

/// A card whose variants `A` and `B` have a slot each.
fn card() -> Game {
    let root = |state: &str| variant(state, vec![slot("Slot", [10.0, 10.0, 48.0, 48.0])]);
    let sets = vec![("card.ui.json", set("Card", vec![root("A"), root("B")]))];
    Game::new(vec![host("Card", "card.ui.json", root("A"))], sets)
}

fn switch(game: &mut Game, ui: &SpawnedUi, key: &str, state: &str) {
    let host = ui.get(key).expect("a host");
    let mut host = game.app.world_mut().entity_mut(host);
    host.insert(UiVariantState::from(state));
    game.app.update();
}

#[test]
fn a_part_stands_in_later_variants_too() {
    for is_live in [false, true] {
        let mut game = card();
        let mut dress = UiDress::default();
        if !is_live {
            dress.subtree("Slot", &icon(), Some("Group-Art"));
        }
        let ui = spawn_dressed(&mut game, dress);
        if is_live {
            assert!(put(&mut game, &ui, "Slot", &icon(), Some("Group-Art")));
        }
        switch(&mut game, &ui, "Card", "B");
        let ring = ui.get("State=B/Slot/Group-Art/Ring").expect("a ring");
        assert_near(exact_place(&game.app, ring), [116.0, 222.0, 30.0, 18.0]);
        assert_eq!((ui.all("Ring").count(), game.count("Old")), (2, 0));
    }
}

#[test]
fn a_part_with_the_name_of_its_slot_does_not_hold_itself() {
    let mut icon = icon();
    icon.tree.root.name = "Slot-A".into();
    let mut game = Game::new(slots(), vec![]);
    let mut dress = UiDress::default();
    dress.instance("Slot-A", &icon);
    let ui = spawn_dressed(&mut game, dress);
    assert_eq!(ui.all("Slot-A").count(), 2);
    icon.tree.root.fills = vec![solid(RED)];
    assert!(put(&mut game, &ui, "Slot-A", &icon, None));
    assert_eq!((ui.all("Slot-A").count(), game.count("Slot-A")), (2, 2));
}

#[test]
fn a_slot_that_hugs_its_content_keeps_its_size() {
    let mut hug = slot("Slot", [0.0; 4]);
    hug.layout = LayoutSpec::Flex {
        direction: FlexDir::Row,
        wrap: false,
        gap: 0.0,
        cross_gap: 0.0,
        padding: [5.0; 4].into(),
        strokes_included: true,
        main_align: MainAlign::Min,
        cross_align: CrossAlign::Min,
        width_sizing: AxisSizing::Hug,
        height_sizing: AxisSizing::Hug,
        limits: default(),
        rect: rect([100.0, 200.0, 48.0, 48.0]),
        pin: Some(default()),
    };
    for is_live in [false, true] {
        let mut game = Game::new(vec![hug.clone()], vec![]);
        let mut dress = UiDress::default();
        if !is_live {
            dress.subtree("Slot", &icon(), Some("Group-Art"));
        }
        let ui = spawn_dressed(&mut game, dress);
        if is_live {
            assert!(put(&mut game, &ui, "Slot", &icon(), Some("Group-Art")));
        }
        for key in ["Slot", "Group-Art"] {
            let node = ui.get(key).expect("a node");
            assert_near(exact_place(&game.app, node), [100.0, 200.0, 48.0, 48.0]);
        }
    }
}

#[test]
fn a_set_in_a_slot_shows_its_state_and_its_late_variants_are_as_small() {
    let square = |state: &str, children: Vec<UiNode>| {
        let mut root = variant(state, children);
        root.layout = LayoutSpec::absolute(rect([0.0, 0.0, 200.0, 200.0]), default());
        root
    };
    let badge = host("Badge", "badge.ui.json", square("A", vec![]));
    let dot = || vec![frame("Dot", [20.0, 40.0, 100.0, 60.0])];
    let badges = set("Badge", vec![square("A", vec![]), square("B", dot())]);
    let mut kit = set(
        "Kit",
        vec![square("Off", vec![]), square("On", vec![badge])],
    );
    kit.root.layout = LayoutSpec::absolute(rect([0.0, 0.0, 200.0, 200.0]), default());
    let sets = vec![("kit.ui.json", kit), ("badge.ui.json", badges)];
    let mut game = Game::new(vec![slot("Slot", [100.0, 200.0, 50.0, 50.0])], sets);
    let trees = game.app.world().resource::<Assets<UiTreeAsset>>();
    let kit = trees.get(&game.sets[0]).expect("a set").clone();
    let mut dress = UiDress::default();
    dress.instance("Slot", &kit).state("Kit", "On");
    let ui = spawn_dressed(&mut game, dress);
    assert_eq!(game.shown(ui.get("Kit").expect("a host")), "State=On");
    switch(&mut game, &ui, "Badge", "B");
    // The badge stands at [100, 200] in the kit, which is drawn at a quarter.
    let dot = ui.get("Dot").expect("a dot");
    assert_near(exact_place(&game.app, dot), [130.0, 260.0, 25.0, 15.0]);
}

#[test]
fn a_new_part_takes_the_fade_of_its_slot() {
    let mut faded = slot("Slot", [100.0, 200.0, 48.0, 48.0]);
    faded.opacity = 0.5;
    let mut game = Game::new(vec![faded, slot("Slot-A", [0.0, 0.0, 70.0, 70.0])], vec![]);
    let ui = spawn_dressed(&mut game, UiDress::default());
    let fade = UiOpacity(0.25);
    game.app.world_mut().entity_mut(ui.root).insert(fade);
    game.app.update();
    assert!(put(&mut game, &ui, "Slot-A", &emblem(), None));
    let emblem_node = ui.get("Slot-A/Emblem").expect("an emblem");
    assert_eq!(
        get::<BackgroundColor>(&game.app, emblem_node).0.alpha(),
        0.25
    );
    assert!(put(&mut game, &ui, "Slot", &emblem(), None));
    let emblem_node = ui.get("Slot/Emblem").expect("an emblem");
    let ink = get::<BackgroundColor>(&game.app, emblem_node).0;
    assert_eq!(ink.alpha(), 1.0, "the slot fades as one picture");
}
