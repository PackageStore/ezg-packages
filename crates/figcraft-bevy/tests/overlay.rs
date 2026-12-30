//! Screens over a 3D view, and parts of a screen on their own.

mod common;

use bevy::log::LogPlugin;
use bevy::prelude::*;
use bevy::render::RenderPlugin;
use bevy::render::settings::{RenderCreation, WgpuSettings};
use bevy::window::WindowResolution;
use common::*;
use figcraft_bevy::schema::*;
use figcraft_bevy::{
    FigCraftUiPlugin, SpawnedUi, UiTreeAsset, UiVariantHost, spawn_ui_overlay,
    spawn_ui_overlay_layers, spawn_ui_subtree, spawn_ui_tree,
};

const BARE: BindSpec = BindSpec {
    bind_id: None,
    control: None,
    state_group: None,
    role: None,
    rect_only: false,
    no_paint: true,
    interactive: false,
    unity_or_bevy_keep: Vec::new(),
};

fn asset(tree: UiTree) -> UiTreeAsset {
    UiTreeAsset {
        tree,
        images: default(),
        sets: default(),
    }
}

/// A box with every paint there is, and a red one in it.
fn painted(name: &str, rect: [f32; 4]) -> UiNode {
    let mut dot = frame("Dot", [10.0, 10.0, 20.0, 20.0]);
    dot.fills = vec![solid(RED)];
    let mut node = frame(name, rect);
    node.fills = vec![solid(INK), solid(RED)];
    node.stroke = Some(StrokeSpec {
        weight: 4.0,
        align: StrokeAlign::Inside,
        srgb: INK,
    });
    node.shadows = vec![BoxShadowSpec {
        offset: [0.0, 4.0],
        blur: 8.0,
        spread: 2.0,
        color_srgb: INK,
        linear_veil_ink: false,
    }];
    node.children = vec![dot];
    node
}

/// A screen with a green stand-in for the 3D view, a popup in it and a hidden toast.
fn result() -> UiTree {
    let mut popup = painted("Popup", [100.0, 200.0, 400.0, 300.0]);
    popup.children.push(text("Title", "WON"));
    let mut toast = bound(painted("Toast", [0.0, 50.0, 300.0, 80.0]), "toast");
    toast.visible = false;
    let mut tree = screen(vec![popup, toast]);
    tree.root.fills = vec![solid([0.0, 1.0, 0.0, 1.0])];
    tree
}

fn show(
    asset: &UiTreeAsset,
    spawn: fn(&mut Commands, &UiTreeAsset) -> SpawnedUi,
) -> (App, SpawnedUi) {
    let mut app = app(1080, 2400);
    let ui = spawn(&mut app.world_mut().commands(), asset);
    app.update();
    (app, ui)
}

fn part(asset: &UiTreeAsset, key: &str) -> Option<(App, SpawnedUi)> {
    let mut app = app(1080, 2400);
    let ui = spawn_ui_subtree(&mut app.world_mut().commands(), asset, key)?;
    app.update();
    Some((app, ui))
}

/// The app of a game that sets `UiScale` itself.
fn app_scaled_by_the_game(width: u32, height: u32, scale: f32) -> App {
    let no_gpu = WgpuSettings {
        backends: None,
        ..default()
    };
    let plugins = DefaultPlugins
        .build()
        .disable::<LogPlugin>()
        .set(WindowPlugin {
            primary_window: Some(Window {
                resolution: WindowResolution::new(width, height).with_scale_factor_override(1.0),
                ..default()
            }),
            ..default()
        })
        .set(RenderPlugin {
            render_creation: RenderCreation::Automatic(Box::new(no_gpu)),
            ..default()
        });
    let mut app = App::new();
    app.add_plugins((plugins, FigCraftUiPlugin { design_frame: None }))
        .insert_resource(UiScale(scale));
    app.finish();
    app.cleanup();
    app.world_mut().spawn(Camera2d);
    app.update();
    app
}

/// A layer over the whole design frame that nobody gave a constraint, as the exporter writes it.
fn over_all(name: &str, fills: Vec<FillSpec>) -> UiNode {
    let layout = LayoutSpec::Absolute {
        rect: rect([0.0, 0.0, 1080.0, 2400.0]),
        constraints: Constraints::default(),
        safe_area_anchor: SafeAreaAnchor::Stretch,
    };
    let mut node = UiNode::new(name, name, UiNodeKind::Shape, layout);
    node.fills = fills;
    node
}

fn is_painted(app: &App, entity: Entity) -> bool {
    let fill = app.world().get::<BackgroundColor>(entity);
    let stroke = app.world().get::<BorderColor>(entity);
    fill.is_some_and(|fill| !fill.0.is_fully_transparent())
        || stroke.is_some_and(|stroke| !stroke.is_fully_transparent())
        || app.world().get::<BoxShadow>(entity).is_some()
}

#[test]
fn a_node_without_paint_keeps_its_box_and_its_children() {
    let mut bare = painted("Card", [100.0, 200.0, 400.0, 300.0]);
    let (app, ui) = show(&asset(screen(vec![bare.clone()])), spawn_ui_tree);
    let dot = place(&app, ui.by_name["Dot"]);
    let layers = get::<Children>(&app, ui.by_name["Card"]).len();
    assert!(layers > 1, "paints under the dot");

    bare.bind = Some(BARE);
    let (app, ui) = show(&asset(screen(vec![bare])), spawn_ui_tree);
    let card = ui.by_name["Card"];
    assert_eq!(place(&app, card), [100.0, 200.0, 400.0, 300.0]);
    assert!(!is_painted(&app, card));
    assert_eq!(get::<Children>(&app, card).len(), 1, "the dot alone");
    assert_eq!(place(&app, ui.by_name["Dot"]), dot);
    assert!(is_painted(&app, ui.by_name["Dot"]));
}

#[test]
fn an_overlay_leaves_out_the_paint_of_its_root_alone() {
    let result = asset(result());
    let (app, ui) = show(&result, spawn_ui_tree);
    assert!(is_painted(&app, ui.root));

    let (app, ui) = show(&result, spawn_ui_overlay);
    assert!(!is_painted(&app, ui.root));
    assert_eq!(place(&app, ui.root), [0.0, 0.0, 1080.0, 2400.0]);
    let popup = ui.by_name["Popup"];
    assert_eq!(place(&app, popup), [100.0, 200.0, 400.0, 300.0]);
    let layers = get::<Children>(&app, popup).iter();
    assert_eq!(layers.filter(|it| is_painted(&app, *it)).count(), 4);
    assert!(ui.get("toast").is_some() && ui.get("Title").is_some());
}

#[test]
fn a_veil_covers_a_wider_and_a_taller_screen() {
    let stops = [(0.0, INK), (1.0, RED)];
    let fade = FillSpec::LinearGradient {
        from: [0.5, 0.0],
        to: [0.5, 1.0],
        stops: stops
            .map(|(position, srgb)| GradientStop { position, srgb })
            .into(),
    };
    let veils = asset(screen(vec![
        over_all("Veil", vec![solid(INK)]),
        over_all("Fade", vec![solid(INK), fade]),
    ]));
    let alone = |commands: &mut Commands, veils: &UiTreeAsset| {
        spawn_ui_overlay_layers(commands, veils, &["Veil", "Fade"])
    };
    for [width, height] in [[1480, 2400], [1768, 2208], [960, 2658]] {
        let whole = [0.0, 0.0, width as f32, height as f32];
        let own_scale = app_scaled_by_the_game(width, height, 0.75);
        for mut app in [app(width, height), own_scale] {
            for spawn in [spawn_ui_tree, spawn_ui_overlay, alone] {
                let ui = spawn(&mut app.world_mut().commands(), &veils);
                app.update();
                assert_eq!(place(&app, ui.by_name["Veil"]), whole);
                assert_eq!(place(&app, ui.by_name["Fade"]), whole);
            }
        }
    }
}

#[test]
fn what_is_more_than_a_veil_stays_in_the_middle() {
    let whole = [0.0, 0.0, 1080.0, 2400.0];
    let mut stage = over_all("Stage", vec![solid(INK)]);
    stage.children = vec![frame("Road", [416.0, 0.0, 248.0, 2400.0])];
    let mut castle = over_all("Castle", vec![solid(INK)]);
    castle.node_kind = UiNodeKind::ComponentVariantHost;
    castle.children = vec![frame("Faction=Red", whole)];
    let picture = image("sky.png", ImageFilterSpec::default());
    let centered = Constraints {
        horizontal: HConstraint::Center,
        vertical: VConstraint::TopBottom,
    };
    let mut held = pinned("Held", whole, centered);
    let mut bar = frame("Bar", [0.0, 0.0, 1080.0, 180.0]);
    held.fills = vec![solid(INK)];
    bar.fills = vec![solid(INK)];
    let sky = over_all("Sky", vec![solid(INK), picture]);
    let tree = asset(screen(vec![sky, stage, castle, held, bar]));

    let mut app = app(1480, 2400);
    for spawn in [spawn_ui_tree, spawn_ui_overlay] {
        let ui = spawn(&mut app.world_mut().commands(), &tree);
        app.update();
        let at = |name: &str| place(&app, ui.by_name[name]);
        for name in ["Sky", "Stage", "Castle", "Faction=Red", "Held"] {
            assert_eq!(at(name), [200.0, 0.0, 1080.0, 2400.0], "{name}");
        }
        assert_eq!(at("Road"), [616.0, 0.0, 248.0, 2400.0]);
        assert_eq!(at("Bar"), [200.0, 0.0, 1080.0, 180.0]);
    }
}

#[test]
fn a_part_spawns_as_a_component() {
    let result = asset(result());
    let (app, ui) = part(&result, "Popup").expect("a popup");
    assert_eq!(place(&app, ui.root), [0.0, 0.0, 400.0, 300.0]);
    assert_eq!(ui.by_name["Popup"], ui.root);
    assert!(ui.get("Title").is_some());
    assert_eq!(ui.get("Screen"), None, "nothing above it");
    assert_eq!(ui.get("toast"), None, "nothing beside it");
}

#[test]
fn a_part_that_the_design_file_hides_shows() {
    let (app, ui) = part(&asset(result()), "toast").expect("a toast");
    assert_eq!(get::<Node>(&app, ui.root).display, Display::Flex);
    assert_eq!(place(&app, ui.root), [0.0, 0.0, 300.0, 80.0]);
}

#[test]
fn a_part_is_found_by_its_bind_before_its_name() {
    let named = frame("Gold", [0.0, 0.0, 10.0, 10.0]);
    let bound = bound(frame("Label", [0.0, 0.0, 20.0, 20.0]), "Gold");
    let mut note = frame("Note", [0.0, 0.0, 30.0, 30.0]);
    note.bind = Some(BindSpec {
        role: Some(BindSpec::ROLE_PLACEHOLDER.into()),
        ..default()
    });
    let asset = asset(screen(vec![named, bound, note]));
    let (app, ui) = part(&asset, "Gold").expect("a part");
    assert_eq!(place(&app, ui.root)[2], 20.0);
    assert!(part(&asset, "Note").is_none(), "a placeholder");
    assert!(part(&asset, "Missing").is_none());
}

#[test]
fn a_part_is_found_by_its_path() {
    let bar = |name: &str, width: f32| {
        let mut bar = frame(name, [0.0, 0.0, 400.0, 40.0]);
        bar.children = vec![frame("Fill", [0.0, 0.0, width, 40.0])];
        bar
    };
    let mut btn = frame("Btn", [0.0, 0.0, 120.0, 40.0]);
    btn.node_kind = UiNodeKind::ComponentVariantHost;
    btn.children = vec![bar("State=Ready", 30.0)];
    let asset = asset(screen(vec![bar("Enemy", 10.0), bar("Ours", 20.0), btn]));
    let paths = [
        ("Fill", 10.0),
        ("Ours/Fill", 20.0),
        ("Screen/Ours/Fill", 20.0),
        ("Btn/Fill", 30.0),
    ];
    for (path, width) in paths {
        let (app, ui) = part(&asset, path).expect("a part");
        assert_eq!(place(&app, ui.root)[2], width, "{path}");
    }
    assert!(part(&asset, "Screen/Fill").is_none());
    let (_, ui) = part(&asset, "Screen/Ours").expect("a part");
    assert!(ui.get("Ours/Fill").is_some());
    assert_eq!(ui.get("Screen/Ours/Fill"), None, "nothing above it");
}

#[test]
fn a_part_may_be_a_host_of_variants() {
    let mut host = frame("Btn", [100.0, 200.0, 120.0, 40.0]);
    host.node_kind = UiNodeKind::ComponentVariantHost;
    host.children = vec![
        frame("State=Ready", [0.0, 0.0, 120.0, 40.0]),
        frame("State=Surge", [0.0, 0.0, 120.0, 40.0]),
    ];
    let (app, ui) = part(&asset(screen(vec![host])), "Btn").expect("a host");
    let shown = get::<UiVariantHost>(&app, ui.root).shown();
    assert_eq!(shown, Some(ui.by_name["State=Ready"]));
    assert_eq!(place(&app, ui.root), [0.0, 0.0, 120.0, 40.0]);
}

#[test]
fn a_set_is_a_part_of_itself() {
    let mut set = component(frame("Btn", [0.0, 0.0, 120.0, 40.0]));
    set.kind = UiTreeKind::ComponentSet;
    set.variants = vec![UiVariant {
        id: "2".into(),
        name: "State=Ready".into(),
        props: variant_props("State=Ready"),
        root: frame("State=Ready", [0.0, 0.0, 120.0, 40.0]),
    }];
    let (app, ui) = part(&asset(set), "Btn").expect("a set");
    assert!(get::<UiVariantHost>(&app, ui.root).shown().is_some());
}
