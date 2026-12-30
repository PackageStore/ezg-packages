//! Letters that stand between two pixels are drawn for that place.

mod common;

use bevy::prelude::*;
use bevy::text::{PositionedGlyph, TextLayoutInfo};
use bevy::ui::{ComputedNode, UiGlobalTransform, UiTransform};
use common::*;
use figcraft_bevy::UiText;
use figcraft_bevy::schema::*;

fn label(at: [f32; 2]) -> UiNode {
    let mut node = text("Label", "Go\nthere");
    node.layout = LayoutSpec::absolute(rect([at[0], at[1], 200.0, 80.0]), default());
    let spec = node.text.as_mut().expect("a text");
    spec.outline = Some(TextOutlineSpec {
        width_px: 6.0,
        color_srgb: INK,
    });
    node
}

/// The label in an app of its own, and its lines: the copies of the outline, then the face.
fn shown(at: [f32; 2]) -> (App, Entity, Vec<Entity>) {
    let mut app = app(1080, 2400);
    let ui = spawn(&mut app, screen(vec![label(at)]));
    let text = ui.by_name["Label"];
    let block = get::<Children>(&app, text)[0];
    let lines = get::<Children>(&app, block).to_vec();
    (app, text, lines)
}

fn glyphs(app: &App, line: Entity) -> &[PositionedGlyph] {
    &get::<TextLayoutInfo>(app, line).glyphs
}

/// Corners of the pictures of all letters of `line` on the screen.
fn corners(app: &App, line: Entity) -> Vec<Vec2> {
    let node = get::<ComputedNode>(app, line);
    let from = get::<UiGlobalTransform>(app, line).translation + node.content_box().min;
    let corner = |it: &PositionedGlyph| from + it.position - 0.5 * it.atlas_info.rect.size();
    glyphs(app, line).iter().map(corner).collect()
}

#[track_caller]
fn assert_sharp(app: &App, lines: &[Entity]) {
    for line in lines {
        let corners = corners(app, *line);
        assert_eq!(corners.len(), 7);
        for corner in corners {
            let off = (corner - corner.round()).abs().max_element();
            assert!(off < 0.001, "{corner} is {off} off the pixels");
        }
    }
}

/// Middle of what the first letter of the face paints on the screen.
fn ink(app: &App, face: Entity) -> Vec2 {
    let picture = &glyphs(app, face)[0].atlas_info;
    let sheet = app.world().resource::<Assets<Image>>().get(picture.texture);
    let sheet = sheet.expect("a sheet");
    let (from, size) = (picture.rect.min.as_uvec2(), picture.rect.size().as_uvec2());
    let (mut sum, mut all) = (Vec2::ZERO, 0.0);
    for (x, y) in (0..size.x).flat_map(|x| (0..size.y).map(move |y| (x, y))) {
        let texel = sheet.get_color_at(from.x + x, from.y + y).expect("a texel");
        sum += texel.alpha() * (Vec2::new(x as f32, y as f32) + 0.5);
        all += texel.alpha();
    }
    corners(app, face)[0] + sum / all
}

#[test]
fn the_pictures_of_all_letters_fill_whole_pixels() {
    for at in [[10.0, 20.0], [10.3, 20.6], [-3.4, -7.7]] {
        let (app, _, lines) = shown(at);
        assert_eq!(lines.len(), 7);
        assert_sharp(&app, &lines);
    }
}

#[test]
fn a_letter_is_painted_where_it_stands() {
    let first = |at: [f32; 2]| {
        let (app, text, _) = shown(at);
        ink(&app, get::<UiText>(&app, text).face().expect("a face"))
    };
    let home = first([10.0, 20.0]);
    for step in [[0.25, 0.0], [0.0, 0.25], [0.5, 0.75], [1.75, 0.5]] {
        let moved = first([10.0 + step[0], 20.0 + step[1]]) - home;
        assert!(
            (moved - Vec2::from(step)).length() < 0.02,
            "{moved} for {step:?}"
        );
    }
}

#[test]
fn letters_stay_sharp_when_their_text_moves() {
    let (mut app, text, lines) = shown([10.0, 20.0]);
    let before = corners(&app, lines[6]);
    let slid = UiTransform::from_translation(Val2::px(100.4, 0.6));
    app.world_mut().entity_mut(text).insert(slid);
    for _ in 0..3 {
        app.update();
        assert_sharp(&app, &lines);
        for (now, before) in corners(&app, lines[6]).iter().zip(&before) {
            let error = (*now - *before - Vec2::new(100.4, 0.6)).abs().max_element();
            assert!(error <= 1.0, "{now} after {before}");
        }
    }
}

/// It has no pixels of its own to stand on, and would jump from one to the next as it grows.
#[test]
fn a_scaled_text_keeps_the_exact_places_of_its_letters() {
    let (mut app, text, lines) = shown([10.3, 20.6]);
    let face = lines[6];
    let flat: Vec<_> = glyphs(&app, face).iter().map(|it| it.position).collect();
    let mut scale = |scale: f32| {
        let grown = UiTransform::from_scale(Vec2::splat(scale));
        app.world_mut().entity_mut(text).insert(grown);
        app.update();
        let pen = |it: &PositionedGlyph| {
            it.position - 0.5 * it.atlas_info.rect.size() - it.atlas_info.offset
        };
        let offsets = glyphs(&app, face).iter().map(|it| it.atlas_info.offset);
        assert!(scale == 1.0 || offsets.clone().all(|it| it == it.round()));
        let places: Vec<_> = glyphs(&app, face).iter().map(|it| it.position).collect();
        let pens: Vec<_> = glyphs(&app, face).iter().map(pen).collect();
        (places, pens)
    };
    let (_, grown) = scale(1.1);
    let (_, larger) = scale(1.2);
    assert_eq!(grown, larger);
    assert_eq!(scale(1.0).0, flat);
}
