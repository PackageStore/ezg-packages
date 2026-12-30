//! Trees on a window, after the layout of Bevy.

mod common;

use bevy::prelude::*;
use common::*;
use figcraft_bevy::schema::*;

fn held(horizontal: HConstraint, vertical: VConstraint) -> Constraints {
    Constraints {
        horizontal,
        vertical,
    }
}

fn flow(name: &str, rect: [f32; 4], width: AxisSizing, height: AxisSizing) -> UiNode {
    let layout = LayoutSpec::FlowItem {
        width_sizing: width,
        height_sizing: height,
        limits: SizeLimits::default(),
        rect: common::rect(rect),
    };
    UiNode::new(name, name, UiNodeKind::Frame, layout)
}

fn row(name: &str, rect: [f32; 4], main_align: MainAlign) -> UiNode {
    let layout = LayoutSpec::Flex {
        direction: FlexDir::Row,
        wrap: false,
        gap: 16.0,
        cross_gap: 0.0,
        padding: [10.0, 20.0, 10.0, 20.0].into(),
        strokes_included: true,
        main_align,
        cross_align: CrossAlign::Center,
        width_sizing: AxisSizing::Fixed(rect[2]),
        height_sizing: AxisSizing::Fixed(rect[3]),
        limits: SizeLimits::default(),
        rect: common::rect(rect),
        pin: Some(Pin::default()),
    };
    UiNode::new(name, name, UiNodeKind::Frame, layout)
}

/// A bar at the top, a bar at the bottom and a card in the middle.
fn hud() -> UiTree {
    use {HConstraint as H, VConstraint as V};
    screen(vec![
        pinned("Top", [24.0, 0.0, 300.0, 80.0], held(H::Left, V::Top)),
        pinned(
            "Bottom",
            [40.0, 2280.0, 1000.0, 100.0],
            held(H::Center, V::Bottom),
        ),
        pinned(
            "Card",
            [340.0, 1100.0, 400.0, 200.0],
            held(H::Center, V::Center),
        ),
        pinned(
            "Veil",
            [0.0, 0.0, 1080.0, 2400.0],
            held(H::LeftRight, V::TopBottom),
        ),
    ])
}

#[track_caller]
fn assert_places(window: [u32; 2], wanted: [(&str, [f32; 4]); 4]) {
    let mut app = app(window[0], window[1]);
    let ui = spawn(&mut app, hud());
    for (name, wanted) in wanted {
        assert_eq!(place(&app, ui.by_name[name]), wanted, "{name}");
    }
}

#[test]
fn the_design_frame_shows_as_drawn() {
    assert_places(
        [1080, 2400],
        [
            ("Top", [24.0, 0.0, 300.0, 80.0]),
            ("Bottom", [40.0, 2280.0, 1000.0, 100.0]),
            ("Card", [340.0, 1100.0, 400.0, 200.0]),
            ("Veil", [0.0, 0.0, 1080.0, 2400.0]),
        ],
    );
}

#[test]
fn a_taller_screen_moves_top_and_bottom_apart() {
    assert_places(
        [1080, 2600],
        [
            ("Top", [24.0, 0.0, 300.0, 80.0]),
            ("Bottom", [40.0, 2480.0, 1000.0, 100.0]),
            ("Card", [340.0, 1200.0, 400.0, 200.0]),
            ("Veil", [0.0, 0.0, 1080.0, 2600.0]),
        ],
    );
}

#[test]
fn a_wider_screen_keeps_the_frame_in_its_middle() {
    assert_places(
        [1480, 2400],
        [
            ("Top", [224.0, 0.0, 300.0, 80.0]),
            ("Bottom", [240.0, 2280.0, 1000.0, 100.0]),
            ("Card", [540.0, 1100.0, 400.0, 200.0]),
            ("Veil", [0.0, 0.0, 1480.0, 2400.0]),
        ],
    );
}

#[test]
fn a_smaller_screen_scales_the_frame() {
    assert_places(
        [540, 1200],
        [
            ("Top", [12.0, 0.0, 150.0, 40.0]),
            ("Bottom", [20.0, 1140.0, 500.0, 50.0]),
            ("Card", [170.0, 550.0, 200.0, 100.0]),
            ("Veil", [0.0, 0.0, 540.0, 1200.0]),
        ],
    );
}

#[test]
fn auto_layout_places_its_children() {
    let fixed = AxisSizing::Fixed;
    let mut row = row("Row", [100.0, 200.0, 600.0, 120.0], MainAlign::Min);
    row.children = vec![
        flow("Icon", [20.0, 30.0, 60.0, 60.0], fixed(60.0), fixed(60.0)),
        flow(
            "Bar",
            [96.0, 10.0, 388.0, 100.0],
            AxisSizing::Fill,
            AxisSizing::Fill,
        ),
        flow("Cost", [500.0, 40.0, 80.0, 40.0], fixed(80.0), fixed(40.0)),
    ];
    let mut app = app(1080, 2400);
    let ui = spawn(&mut app, screen(vec![row]));
    let at = |name: &str| place(&app, ui.by_name[name]);
    assert_eq!(at("Row"), [100.0, 200.0, 600.0, 120.0]);
    assert_eq!(at("Icon"), [120.0, 230.0, 60.0, 60.0]);
    assert_eq!(at("Bar"), [196.0, 210.0, 388.0, 100.0]);
    assert_eq!(at("Cost"), [600.0, 240.0, 80.0, 40.0]);
}

#[test]
fn auto_layout_becomes_flex() {
    let mut app = app(1080, 2400);
    let ui = spawn(
        &mut app,
        screen(vec![
            row("Start", [0.0, 0.0, 600.0, 120.0], MainAlign::Min),
            row(
                "Spread",
                [0.0, 200.0, 600.0, 120.0],
                MainAlign::SpaceBetween,
            ),
        ]),
    );
    let node = get::<Node>(&app, ui.by_name["Start"]);
    assert_eq!(node.display, Display::Flex);
    assert_eq!(node.flex_direction, FlexDirection::Row);
    assert_eq!(node.column_gap, px(16));
    assert_eq!(node.padding, UiRect::axes(px(20), px(10)));
    assert_eq!(node.justify_content, JustifyContent::FlexStart);
    assert_eq!(node.align_items, AlignItems::Center);

    let node = get::<Node>(&app, ui.by_name["Spread"]);
    assert_eq!(node.justify_content, JustifyContent::SpaceBetween);
    assert_eq!(node.column_gap, px(0), "FigCraft ignores the gap here");
}

#[test]
fn a_border_does_not_move_the_children() {
    let mut card = frame("Card", [100.0, 100.0, 400.0, 300.0]);
    card.stroke = Some(StrokeSpec {
        weight: 8.0,
        align: StrokeAlign::Inside,
        srgb: INK,
    });
    card.children = vec![
        frame("Title", [24.0, 24.0, 200.0, 40.0]),
        pinned(
            "Close",
            [340.0, 20.0, 40.0, 40.0],
            held(HConstraint::Right, VConstraint::Top),
        ),
    ];
    let mut app = app(1080, 2400);
    let ui = spawn(&mut app, screen(vec![card]));
    assert_eq!(
        place(&app, ui.by_name["Title"]),
        [124.0, 124.0, 200.0, 40.0]
    );
    assert_eq!(place(&app, ui.by_name["Close"]), [440.0, 120.0, 40.0, 40.0]);
}

#[test]
fn halves_of_nested_boxes_do_not_add_up() {
    let mut picture = frame("Icon", [-3.5, 0.0, 60.0, 60.0]);
    picture.children = vec![frame("Vector", [3.5, 0.25, 53.0, 53.0])];
    let mut slot = frame("Slot", [40.5, 20.0, 53.0, 60.0]);
    slot.children = vec![picture];
    for (window, scale) in [([1080, 2400], 1.0), ([540, 1200], 0.5)] {
        let mut app = app(window[0], window[1]);
        let ui = spawn(&mut app, screen(vec![slot.clone()]));
        let vector = exact_place(&app, ui.by_name["Vector"]);
        assert_eq!(vector, [40.5, 20.25, 53.0, 53.0].map(|it| it * scale));
    }
}
