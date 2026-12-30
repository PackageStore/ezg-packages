//! Boxes that follow a screen wider than the design frame, and what stands in them.

mod common;

use bevy::prelude::*;
use bevy::window::WindowResized;
use common::sets::{Game, set};
use common::*;
use figcraft_bevy::schema::*;
use figcraft_bevy::{SpawnedUi, UiVariantState, spawn_ui_tree};

const BAR: [f32; 4] = [0.0, 2160.0, 1080.0, 240.0];

fn held(horizontal: HConstraint, vertical: VConstraint) -> Constraints {
    Constraints {
        horizontal,
        vertical,
    }
}

fn painted(name: &str, rect: [f32; 4], fill: FillSpec) -> UiNode {
    let mut node = frame(name, rect);
    node.fills = vec![fill];
    node
}

fn plate(name: &str, rect: [f32; 4]) -> UiNode {
    let slice = NineSliceSpec {
        border: [8.0; 4],
        max_corner_scale: 1.0,
    };
    let fill = FillSpec::NineSlice {
        asset_path: "plate.png".into(),
        slice,
        tint_srgb: None,
        filters: default(),
    };
    painted(name, rect, fill)
}

/// What stands in a bar as wide as the frame: a plate that hangs over its sides, a line on it and tabs.
fn parts() -> Vec<UiNode> {
    let picture = image("tiles.png", default());
    let badge = held(HConstraint::Right, VConstraint::Top);
    vec![
        plate("Plate", [-20.0, 0.0, 1120.0, 280.0]),
        painted("Line", [0.0, 0.0, 1080.0, 4.0], solid(RED)),
        painted("Picture", [0.0, 10.0, 1080.0, 60.0], picture),
        frame("Left", [30.0, 24.0, 324.0, 150.0]),
        frame("Right", [726.0, 24.0, 324.0, 150.0]),
        pinned("Badge", [1000.0, 10.0, 60.0, 60.0], badge),
    ]
}

fn tab(name: &str) -> UiNode {
    let mut tab = frame(name, [0.0, 0.0, 1080.0, 240.0]);
    tab.children = parts();
    tab
}

fn bar(horizontal: HConstraint) -> UiNode {
    let mut bar = pinned("Bar", BAR, held(horizontal, VConstraint::Bottom));
    bar.children = parts();
    bar
}

fn host(set: Option<&str>) -> UiNode {
    let mut host = bar(HConstraint::LeftRight);
    host.node_kind = UiNodeKind::ComponentVariantHost;
    host.component_set_path = set.map(Into::into);
    host.children = vec![tab("Tab=One")];
    host
}

fn assert_follows(app: &App, ui: &SpawnedUi, width: f32) {
    let side = (width - 1080.0) / 2.0;
    let wanted = [
        ("Bar", BAR[0], BAR[1], width, BAR[3]),
        ("Plate", -20.0, 2160.0, width + 40.0, 280.0),
        ("Line", 0.0, 2160.0, width, 4.0),
        ("Picture", side, 2170.0, 1080.0, 60.0),
        ("Left", side + 30.0, 2184.0, 324.0, 150.0),
        ("Right", side + 726.0, 2184.0, 324.0, 150.0),
        ("Badge", width - 80.0, 2170.0, 60.0, 60.0),
    ];
    for (name, x, y, w, h) in wanted {
        assert_eq!(place(app, ui.by_name[name]), [x, y, w, h], "{name}");
    }
}

/// Makes the window 1480 wide.
fn widen(app: &mut App) {
    let mut windows = app.world_mut().query::<(Entity, &mut Window)>();
    let (window, mut it) = windows.single_mut(app.world_mut()).expect("a window");
    let (width, height) = (1480.0, 2400.0);
    it.resolution.set(width, height);
    app.world_mut().write_message(WindowResized {
        window,
        width,
        height,
    });
    app.update();
}

#[test]
fn a_bar_as_wide_as_the_screen_keeps_its_tabs_in_the_middle() {
    for width in [1080, 1480] {
        for bar in [bar(HConstraint::LeftRight), host(None)] {
            let mut app = app(width, 2400);
            let ui = spawn(&mut app, screen(vec![bar]));
            assert_follows(&app, &ui, width as f32);
        }
    }
}

#[test]
fn a_bar_in_a_box_as_wide_as_the_screen_follows_too() {
    let all = held(HConstraint::LeftRight, VConstraint::TopBottom);
    let mut page = pinned("Page", [0.0, 0.0, 1080.0, 2400.0], all);
    page.children = vec![bar(HConstraint::LeftRight)];
    let mut app = app(1480, 2400);
    let ui = spawn(&mut app, screen(vec![page]));
    assert_follows(&app, &ui, 1480.0);
}

#[test]
fn a_variant_that_comes_later_stands_as_the_one_before() {
    let tabs = set("Bar", vec![tab("Tab=One"), tab("Tab=Two")]);
    let mut game = Game::new(vec![host(Some("bar.ui.json"))], vec![("bar.ui.json", tabs)]);
    widen(&mut game.app);
    let ui = spawn_ui_tree(&mut game.app.world_mut().commands(), &game.screen);
    game.app.update();
    let bar = ui.by_name["Bar"];
    let state = UiVariantState::from("Two");
    game.app.world_mut().entity_mut(bar).insert(state);
    game.app.update();
    assert_eq!(game.shown(bar), "Tab=Two");

    let late = get::<Children>(&game.app, bar)[1];
    let parts = get::<Children>(&game.app, late);
    let at = |part: usize| place(&game.app, parts[part]);
    assert_eq!(at(0), [-20.0, 2160.0, 1520.0, 280.0], "Plate");
    assert_eq!(at(3), [230.0, 2184.0, 324.0, 150.0], "Left");
}

/// The design file shows them that way, at the width of the frame too.
#[test]
fn boxes_with_a_width_of_their_own_keep_their_parts_at_the_left() {
    let across = held(HConstraint::LeftRight, VConstraint::Top);
    let mut card = pinned("Card", [40.0, 100.0, 1000.0, 200.0], across);
    card.children = vec![frame("Title", [24.0, 20.0, 300.0, 40.0])];
    let mut meter = pinned("Meter", [0.0, 400.0, 1080.0, 40.0], across);
    meter.node_kind = UiNodeKind::ComponentVariantHost;
    meter.resized = [true, false];
    let mut full = frame("HP=Full", [0.0, 0.0, 188.0, 40.0]);
    full.children = vec![frame("Level", [4.0, 0.0, 180.0, 40.0])];
    meter.children = vec![full];
    for width in [1080, 1480] {
        let mut app = app(width, 2400);
        let ui = spawn(&mut app, screen(vec![card.clone(), meter.clone()]));
        let at = |name: &str| place(&app, ui.by_name[name]);
        assert_eq!(at("Card")[2], width as f32 - 80.0);
        assert_eq!(at("Title"), [64.0, 120.0, 300.0, 40.0]);
        assert_eq!(at("HP=Full")[2], width as f32);
        assert_eq!(at("Level"), [4.0, 400.0, 180.0, 40.0]);
    }
}
