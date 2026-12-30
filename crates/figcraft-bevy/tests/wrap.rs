//! Auto layouts that wrap and whose children just fill a line.

mod common;

use bevy::prelude::*;
use common::*;
use figcraft_bevy::schema::*;
use figcraft_bevy::{SpawnedUi, UiTreeAsset, spawn_ui_tree};

/// Windows where the lengths of a line add up to more than the line once `f32` has scaled each of them.
const HARSH: [([u32; 2], u32); 4] = [
    ([1091, 2409], 1),
    ([1200, 2406], 1),
    ([1092, 3000], 1),
    ([414, 896], 2),
];

/// `length` is that of a line.
fn wrapping(direction: FlexDir, length: f32, gap: f32, children: Vec<UiNode>) -> UiNode {
    let line = AxisSizing::Fixed(length);
    let (width_sizing, height_sizing, size) = match direction {
        FlexDir::Row => (line, AxisSizing::Hug, [length, 500.0]),
        FlexDir::Column => (AxisSizing::Hug, line, [500.0, length]),
    };
    let layout = LayoutSpec::Flex {
        direction,
        wrap: true,
        gap,
        cross_gap: 80.0,
        padding: default(),
        strokes_included: true,
        main_align: MainAlign::Min,
        cross_align: CrossAlign::Min,
        width_sizing,
        height_sizing,
        limits: default(),
        rect: rect([30.0, 100.0, size[0], size[1]]),
        pin: Some(Pin::default()),
    };
    let mut node = UiNode::new("Box", "Box", UiNodeKind::Frame, layout);
    node.children = children;
    node
}

fn item([width, height]: [f32; 2]) -> UiNode {
    let layout = LayoutSpec::FlowItem {
        width_sizing: AxisSizing::Fixed(width),
        height_sizing: AxisSizing::Fixed(height),
        limits: default(),
        rect: rect([0.0, 0.0, width, height]),
    };
    UiNode::new("Item", "Item", UiNodeKind::Frame, layout)
}

/// Twelve cards, four in a line: 4 × 237 + 3 × 24 = 1020.
fn cards(direction: FlexDir) -> UiNode {
    let size = match direction {
        FlexDir::Row => [237.0, 280.0],
        FlexDir::Column => [280.0, 237.0],
    };
    wrapping(direction, 1020.0, 24.0, vec![item(size); 12])
}

/// Two tags in one line: 102 + 6 + 192 = 300.
fn tags() -> UiNode {
    let tags = [102.0, 192.0].map(|width| item([width, 40.0]));
    wrapping(FlexDir::Row, 300.0, 6.0, tags.into())
}

/// Changes the auto layout of `node`.
fn with(mut node: UiNode, change: impl Fn(&mut SizeLimits, &mut Option<Pin>)) -> UiNode {
    if let LayoutSpec::Flex { limits, pin, .. } = &mut node.layout {
        change(limits, pin);
    }
    node
}

/// Shows `tree` under a node of the game for one frame.
fn open(app: &mut App, tree: UiTree) -> SpawnedUi {
    let asset = UiTreeAsset {
        tree,
        images: default(),
        sets: default(),
    };
    let game = Node {
        width: percent(100),
        height: percent(100),
        ..default()
    };
    let game = app.world_mut().spawn(game).id();
    let mut commands = app.world_mut().commands();
    let ui = spawn_ui_tree(&mut commands, &asset);
    commands.entity(ui.root).insert(ChildOf(game));
    app.update();
    ui
}

/// How many children of `Box` stand in each of its lines.
fn lines(app: &App, ui: &SpawnedUi, direction: FlexDir) -> Vec<usize> {
    let across = match direction {
        FlexDir::Row => 1,
        FlexDir::Column => 0,
    };
    let children = get::<Children>(app, ui.by_name["Box"]).iter();
    let places: Vec<f32> = children.map(|child| place(app, child)[across]).collect();
    let lines = places.chunk_by(|one, next| one == next);
    lines.map(<[f32]>::len).collect()
}

#[track_caller]
fn assert_lines(windows: &[([u32; 2], u32)], node: &UiNode, direction: FlexDir, wanted: &[usize]) {
    let found = windows.iter().map(|&(size, density)| {
        let mut app = app_at(size, density);
        let ui = open(&mut app, screen(vec![node.clone()]));
        (size, density, lines(&app, &ui, direction))
    });
    let found: Vec<_> = found.collect();
    let is_right = |(.., lines): &([u32; 2], u32, Vec<usize>)| lines == wanted;
    assert!(found.iter().all(is_right), "{found:?}");
}

#[test]
fn a_full_row_keeps_its_last_child() {
    assert_lines(&HARSH, &cards(FlexDir::Row), FlexDir::Row, &[4, 4, 4]);
}

#[test]
fn two_tags_that_fill_a_row_stay_in_it() {
    let windows = [([1200, 2415], 1), ([390, 844], 3)];
    assert_lines(&windows, &tags(), FlexDir::Row, &[2]);
}

#[test]
fn a_full_column_keeps_its_last_child() {
    let cards = cards(FlexDir::Column);
    assert_lines(&HARSH, &cards, FlexDir::Column, &[4, 4, 4]);
}

#[test]
fn a_full_row_with_a_largest_size_keeps_its_last_child() {
    let cards = with(cards(FlexDir::Row), |limits, _| {
        limits.max_width = Some(1020.0);
    });
    assert_lines(&HARSH, &cards, FlexDir::Row, &[4, 4, 4]);
}

/// The row flows in another auto layout, is a tree of its own, or is a variant in a host.
#[test]
fn a_full_row_keeps_its_last_child_wherever_it_stands() {
    let row = || cards(FlexDir::Row);
    let mut column = wrapping(
        FlexDir::Column,
        2000.0,
        0.0,
        vec![with(row(), |_, pin| *pin = None)],
    );
    column.name = "Column".into();
    let host = |resized| {
        let mut host = row();
        host.name = "Host".into();
        host.node_kind = UiNodeKind::ComponentVariantHost;
        host.resized = [resized, false];
        host.children = vec![row()];
        host
    };
    let trees = [
        ("flowing", screen(vec![column])),
        ("alone", component(row())),
        ("in a host", screen(vec![host(false)])),
        ("over a host", screen(vec![host(true)])),
    ];
    let mut found = Vec::new();
    for (place, tree) in trees {
        for (size, density) in HARSH {
            let mut app = app_at(size, density);
            let ui = open(&mut app, tree.clone());
            let lines = lines(&app, &ui, FlexDir::Row);
            if lines != [4, 4, 4] {
                found.push((place, size, lines));
            }
        }
    }
    assert!(found.is_empty(), "{found:?}");
}

#[test]
fn what_a_line_has_to_spare_does_not_show() {
    let mut app = app(1080, 2400);
    let ui = open(&mut app, screen(vec![cards(FlexDir::Row)]));
    let [left, top, width, _] = place(&app, ui.by_name["Box"]);
    assert_eq!([left, top, width], [30.0, 100.0, 1020.0]);

    let too_wide = wrapping(FlexDir::Row, 1019.0, 24.0, vec![item([237.0, 280.0]); 4]);
    assert_lines(&[([1080, 2400], 1)], &too_wide, FlexDir::Row, &[3, 1]);
}
