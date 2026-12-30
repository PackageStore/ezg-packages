//! Texts in the frame in which `UiScale` changes.

mod common;

use bevy::camera::Viewport;
use bevy::ecs::system::RunSystemOnce;
use bevy::prelude::*;
use bevy::text::{ComputedTextBlock, TextLayoutInfo};
use common::sets::{Game, host, set, variant};
use common::*;
use figcraft_bevy::schema::*;
use figcraft_bevy::{UiTreeAsset, spawn_ui_subtree, spawn_ui_tree};

const NEW: f32 = 0.5;
/// Lines of each text: six of the outline and the face.
const COPIES: usize = 7;

/// Scale, place and letters of a line of a text.
type Line = (f32, [f32; 4], Vec<Vec2>);

/// A node of the game that is on the screen before the tree.
#[derive(Component)]
struct Hud;

fn asset(tree: UiTree) -> UiTreeAsset {
    UiTreeAsset {
        tree,
        images: default(),
        sets: default(),
    }
}

/// A panel in a panel with a text whose place needs all that the plugin measures.
fn panel() -> UiNode {
    let mut label = text("Label", "Go on\nnow");
    label.layout = LayoutSpec::absolute(rect([10.0, 20.0, 200.0, 101.0]), default());
    let spec = label.text.as_mut().expect("a text");
    spec.leading_trim = LeadingTrim::CapHeight;
    spec.style.line_height = LineHeightSpec::Auto;
    spec.outline = Some(TextOutlineSpec {
        width_px: 4.0,
        color_srgb: INK,
    });
    let mut inner = frame("Inner", [30.0, 40.0, 300.0, 200.0]);
    inner.children = vec![label];
    let mut panel = frame("Panel", [100.0, 200.0, 400.0, 300.0]);
    panel.children = vec![inner];
    panel
}

fn lines(app: &mut App) -> Vec<Line> {
    let world = app.world_mut();
    let mut texts = world.query::<(Entity, &ComputedTextBlock, &TextLayoutInfo)>();
    let texts = texts.iter(world).map(|(entity, text, placed)| {
        let letters = placed.glyphs.iter().map(|glyph| glyph.position);
        (entity, text.buffer().scale(), letters.collect())
    });
    let texts: Vec<(Entity, f32, Vec<Vec2>)> = texts.collect();
    let lines = texts.into_iter();
    let lines = lines.map(|(entity, scale, letters)| (scale, exact_place(app, entity), letters));
    let mut lines: Vec<Line> = lines.collect();
    lines.sort_by(|(_, one, _), (_, other, _)| one.partial_cmp(other).expect("numbers"));
    lines
}

/// All texts stand at `NEW` after one frame.
#[track_caller]
fn assert_settled(app: &mut App, count: usize) {
    let first = lines(app);
    let scales: Vec<f32> = first.iter().map(|(scale, ..)| *scale).collect();
    assert_eq!(scales, vec![NEW; count * COPIES]);
    app.update();
    assert!(lines(app) == first, "a text moves in the second frame");
}

fn spawn_hud(app: &mut App) -> Entity {
    let node = Node {
        width: percent(100),
        height: percent(100),
        ..default()
    };
    let hud = app.world_mut().spawn((node, Hud)).id();
    app.update();
    hud
}

/// Spawns `Panel` in `Update`, under `parent` or as a screen, after the game has set the scale there.
fn open(app: &mut App, scale: Option<f32>, parent: Option<Entity>) {
    let asset = asset(screen(vec![panel()]));
    let open = move |mut commands: Commands, mut ui_scale: ResMut<UiScale>| {
        if let Some(scale) = scale {
            ui_scale.0 = scale;
        }
        let Some(parent) = parent else {
            spawn_ui_tree(&mut commands, &asset);
            return;
        };
        let ui = spawn_ui_subtree(&mut commands, &asset, "Panel").expect("a panel");
        commands.entity(ui.root).insert(ChildOf(parent));
    };
    app.world_mut().run_system_once(open).expect("a system");
    app.update();
}

/// Makes the camera so small that the plugin fits the frame of the design at `NEW`.
fn shrink(app: &mut App) {
    let mut cameras = app.world_mut().query::<&mut Camera>();
    let mut camera = cameras.single_mut(app.world_mut()).expect("a camera");
    camera.viewport = Some(Viewport {
        physical_size: UVec2::new(540, 1200),
        ..default()
    });
}

/// The texts of `Panel` where the scale never changes.
fn wanted(is_in_hud: bool) -> Vec<Line> {
    let mut app = app_with_own_scale();
    app.insert_resource(UiScale(NEW));
    let hud = is_in_hud.then(|| spawn_hud(&mut app));
    open(&mut app, None, hud);
    app.update();
    lines(&mut app)
}

#[test]
fn a_new_tree_has_the_new_scale() {
    let mut app = app_with_own_scale();
    open(&mut app, Some(NEW), None);
    assert!(lines(&mut app) == wanted(false));
    assert_settled(&mut app, 1);
}

/// Bevy hands down the scale in the order of the archetypes, so the first part of a game may do well
/// where the second does not.
#[test]
fn a_new_part_has_the_new_scale_under_an_old_node() {
    for (is_fitted, has_earlier_part) in
        [(false, false), (false, true), (true, false), (true, true)]
    {
        let mut app = if is_fitted {
            app(1080, 2400)
        } else {
            app_with_own_scale()
        };
        if has_earlier_part {
            let old = app.world_mut().spawn(Node::default()).id();
            app.update();
            open(&mut app, None, Some(old));
            app.world_mut().entity_mut(old).despawn();
        }
        let hud = spawn_hud(&mut app);
        if is_fitted {
            shrink(&mut app);
        }
        open(&mut app, (!is_fitted).then_some(NEW), Some(hud));
        assert_eq!(app.world().resource::<UiScale>().0, NEW);
        assert!(
            lines(&mut app) == wanted(true),
            "fitted: {is_fitted}, second: {has_earlier_part}"
        );
        assert_settled(&mut app, 1);
    }
}

#[test]
fn a_tree_that_is_here_follows_the_scale() {
    let mut app = app_with_own_scale();
    let hud = spawn_hud(&mut app);
    open(&mut app, None, Some(hud));
    app.insert_resource(UiScale(NEW));
    app.update();
    assert!(lines(&mut app) == wanted(true));
    assert_settled(&mut app, 1);
}

/// A variant spawns and a part takes a slot in nodes that have the old scale. The second screen has no
/// parent, so its root comes after nodes like those in it.
#[test]
fn what_comes_into_an_old_tree_has_the_new_scale() {
    let cards = set(
        "Card",
        vec![variant("A", vec![]), variant("B", vec![panel()])],
    );
    let card = host("Card", "card.ui.json", variant("A", vec![]));
    let slot = frame("Slot", [0.0, 0.0, 400.0, 300.0]);
    let mut game = Game::new(vec![card, slot], vec![("card.ui.json", cards)]);
    let hud = spawn_hud(&mut game.app);
    for parent in [Some(hud), None] {
        let screen = game.screen.clone();
        let ui = game.run(move |mut commands: Commands| {
            let ui = spawn_ui_tree(&mut commands, &screen);
            if let Some(parent) = parent {
                commands.entity(ui.root).insert(ChildOf(parent));
            }
            ui
        });
        game.app.update();
        if parent.is_none() {
            shrink(&mut game.app);
        }
        let part = asset(component(panel()));
        game.run(move |mut commands: Commands, mut states: Query<_>| {
            assert!(ui.set_bound_state("Card", "B", &mut states));
            assert!(ui.set_bound_instance("Slot", &part, &mut commands));
        });
        game.app.update();
    }
    assert_settled(&mut game.app, 4);
}
