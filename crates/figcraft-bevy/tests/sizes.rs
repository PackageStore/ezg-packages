//! Limits, strokes that take room and turned boxes in an auto layout.

mod common;

use std::f32::consts::FRAC_PI_2;

use bevy::prelude::*;
use common::*;
use figcraft_bevy::schema::*;

struct Row {
    rect: [f32; 4],
    width: AxisSizing,
    limits: SizeLimits,
    strokes_included: bool,
    children: Vec<UiNode>,
}

impl Default for Row {
    fn default() -> Self {
        Self {
            rect: [100.0, 200.0, 600.0, 120.0],
            width: AxisSizing::Fixed(600.0),
            limits: SizeLimits::default(),
            strokes_included: true,
            children: Vec::new(),
        }
    }
}

/// A row with a padding of 10 whose children stand at its top left.
fn row(name: &str, row: Row) -> UiNode {
    let layout = LayoutSpec::Flex {
        direction: FlexDir::Row,
        wrap: false,
        gap: 0.0,
        cross_gap: 0.0,
        padding: [10.0; 4].into(),
        strokes_included: row.strokes_included,
        main_align: MainAlign::Min,
        cross_align: CrossAlign::Min,
        width_sizing: row.width,
        height_sizing: AxisSizing::Fixed(row.rect[3]),
        limits: row.limits,
        rect: rect(row.rect),
        pin: Some(Pin::default()),
    };
    let mut node = UiNode::new(name, name, UiNodeKind::Frame, layout);
    node.children = row.children;
    node
}

fn flowing(name: &str, width: AxisSizing, limits: SizeLimits) -> UiNode {
    let layout = LayoutSpec::FlowItem {
        width_sizing: width,
        height_sizing: AxisSizing::Fixed(40.0),
        limits,
        rect: rect([10.0, 10.0, 60.0, 40.0]),
    };
    UiNode::new(name, name, UiNodeKind::Frame, layout)
}

fn fixed(name: &str) -> UiNode {
    flowing(name, AxisSizing::Fixed(60.0), SizeLimits::default())
}

#[test]
fn a_box_stays_within_its_limits() {
    let at_least = |width| SizeLimits {
        min_width: Some(width),
        ..default()
    };
    let at_most = |width| SizeLimits {
        max_width: Some(width),
        ..default()
    };
    let badge = |name, limits, y| {
        let children = vec![fixed("Count")];
        let width = AxisSizing::Hug;
        let rect = [0.0, y, 100.0, 60.0];
        row(
            name,
            Row {
                rect,
                width,
                limits,
                children,
                ..default()
            },
        )
    };
    let bar = Row {
        children: vec![flowing("Bar", AxisSizing::Fill, at_most(200.0))],
        ..default()
    };
    let mut app = app(1080, 2400);
    let ui = spawn(
        &mut app,
        screen(vec![
            badge("Free", default(), 0.0),
            badge("Wide", at_least(100.0), 100.0),
            badge("Narrow", at_most(50.0), 400.0),
            row("Row", bar),
        ]),
    );
    let width = |name: &str| place(&app, ui.by_name[name])[2];
    assert_eq!(width("Free"), 80.0, "as wide as what is in it");
    assert_eq!(width("Wide"), 100.0);
    assert_eq!(width("Narrow"), 50.0);
    assert_eq!(width("Bar"), 200.0);
}

#[test]
fn a_stroke_takes_room_only_where_it_counts() {
    let card = |strokes_included| {
        let children = vec![fixed("Icon")];
        let mut card = row(
            "Card",
            Row {
                strokes_included,
                children,
                ..default()
            },
        );
        card.fills = vec![solid(RED)];
        card.stroke = Some(StrokeSpec {
            weight: 8.0,
            align: StrokeAlign::Inside,
            srgb: INK,
        });
        card
    };
    for (strokes_included, wanted, layers) in [(true, 118.0, 0), (false, 110.0, 2)] {
        let mut app = app(1080, 2400);
        let ui = spawn(&mut app, screen(vec![card(strokes_included)]));
        assert_eq!(place(&app, ui.by_name["Icon"])[0], wanted);

        let card = ui.by_name["Card"];
        let children = get::<Children>(&app, card);
        assert_eq!(children.len(), layers + 1);
        let ring = if layers == 0 {
            card
        } else {
            children[layers - 1]
        };
        assert_eq!(get::<Node>(&app, ring).border, px(8).into());
        assert!(app.world().get::<BorderColor>(ring).is_some());
        assert_eq!(place(&app, ring), [100.0, 200.0, 600.0, 120.0]);
    }
}

#[test]
fn a_turned_box_takes_the_room_of_the_upright_one_around_it() {
    let mut turned = fixed("Turned");
    turned.transform = Some(TransformSpec {
        rotation: FRAC_PI_2,
        scale: [2.0, 1.0],
    });
    let children = vec![turned, fixed("Next")];
    let mut app = app(1080, 2400);
    let ui = spawn(
        &mut app,
        screen(vec![row(
            "Row",
            Row {
                children,
                ..default()
            },
        )]),
    );
    let turned = ui.by_name["Turned"];
    let transform = get::<UiTransform>(&app, turned);
    assert_eq!(transform.scale, Vec2::new(2.0, 1.0));
    assert!((transform.rotation.as_radians() - FRAC_PI_2).abs() < 1e-6);
    // 60 × 40, twice as wide and turned: 40 × 120.
    let middle = get::<UiGlobalTransform>(&app, turned).translation;
    assert_eq!(middle.round(), Vec2::new(130.0, 270.0));
    assert_eq!(place(&app, ui.by_name["Next"])[0], 150.0);
}
