//! Shadows behind boxes and rings.

mod common;

use bevy::prelude::*;
use common::*;
use figcraft_bevy::UiOpacity;
use figcraft_bevy::schema::*;

fn card(fills: Vec<FillSpec>, spread: f32) -> UiNode {
    let mut card = frame("Card", [100.0, 100.0, 400.0, 200.0]);
    card.fills = fills;
    card.shadows = vec![BoxShadowSpec {
        offset: [3.0, 5.0],
        blur: 16.0,
        spread,
        color_srgb: [0.0, 0.0, 0.0, 0.5],
        linear_veil_ink: false,
    }];
    card.children = vec![frame("Title", [0.0, 0.0, 100.0, 40.0])];
    card
}

fn show(card: UiNode) -> (App, Entity) {
    let mut app = app(1080, 2400);
    let ui = spawn(&mut app, screen(vec![card]));
    let card = ui.by_name["Card"];
    (app, card)
}

#[test]
fn an_opaque_box_throws_the_shadow_of_bevy() {
    let (mut app, card) = show(card(vec![solid(RED)], 0.0));
    let wanted = ShadowStyle {
        color: Color::srgba(0.0, 0.0, 0.0, 0.5),
        x_offset: px(3),
        y_offset: px(5),
        spread_radius: px(0),
        blur_radius: px(8),
    };
    assert_eq!(get::<BoxShadow>(&app, card).0, [wanted]);
    assert_eq!(get::<Children>(&app, card).len(), 1, "only the title");

    app.world_mut().entity_mut(card).insert(UiOpacity(0.5));
    app.update();
    assert_eq!(get::<BoxShadow>(&app, card).0[0].color.alpha(), 0.25);
}

#[test]
fn a_shadow_that_would_show_through_has_a_node_of_its_own() {
    let glass = vec![solid([1.0, 0.0, 0.0, 0.3])];
    let mut ring = card(Vec::new(), 6.0);
    ring.stroke = Some(StrokeSpec {
        weight: 12.0,
        align: StrokeAlign::Inside,
        srgb: INK,
    });
    // Three deviations of 8, the offset of 5 and a pixel, with a spread of 6 in the others.
    for (card, reach) in [
        (card(glass, 0.0), 30.0),
        (card(vec![solid(RED)], 6.0), 36.0),
        (ring, 36.0),
    ] {
        let (app, card) = show(card);
        assert!(app.world().get::<BoxShadow>(card).is_none());
        let [shadow, body, title] = get::<Children>(&app, card)[..] else {
            panic!("a shadow, the box over it and what is in the box");
        };
        assert_eq!(place(&app, body), place(&app, card));
        assert_eq!(get::<Name>(&app, title).as_str(), "Title");
        assert_eq!(get::<Node>(&app, shadow).border, px(reach).into());
        let (width, height) = (400.0 + 2.0 * reach, 200.0 + 2.0 * reach);
        let wanted = [100.0 - reach, 100.0 - reach, width, height];
        assert_eq!(place(&app, shadow), wanted);
    }
}

#[test]
fn a_dark_shadow_is_as_dense_as_in_the_design_file() {
    let mut card = card(vec![solid(RED)], 0.0);
    card.shadows[0].linear_veil_ink = true;
    let (app, card) = show(card);
    let shadow = get::<BoxShadow>(&app, card).0[0].color;
    let wanted = veil_linear_rgba([0.0; 3], 0.5);
    assert_eq!(shadow.to_linear().to_f32_array(), wanted);
}

#[test]
fn a_box_that_clips_does_not_clip_its_shadow() {
    let mut clipping = card(vec![solid(RED)], 6.0);
    clipping.clip_children = true;
    let (app, card) = show(clipping);
    let shadow = get::<BoxShadow>(&app, card).0[0];
    assert_eq!(shadow.spread_radius, px(12), "6 on each side");
}

#[test]
fn a_box_with_corners_that_bevy_would_cut_throws_a_shadow_of_its_own_shape() {
    let mut arch = card(vec![solid(RED)], 0.0);
    arch.radii = [180.0, 180.0, 0.0, 0.0].into();
    let (app, card) = show(arch);
    assert!(app.world().get::<BoxShadow>(card).is_none());
    assert_eq!(
        get::<Children>(&app, card).len(),
        3,
        "shadow, box and title"
    );
}
