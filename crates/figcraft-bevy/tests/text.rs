//! Texts, their outline and their words while the game runs.

mod common;

use bevy::ecs::system::RunSystemOnce;
use bevy::prelude::*;
use bevy::text::{
    DEFAULT_FONT_DATA, Font, FontFeatureTag, FontFeatures, FontWeight, LetterSpacing, LineBreak,
    LineHeight,
};
use common::*;
use figcraft_bevy::schema::*;
use figcraft_bevy::{SpawnedUi, UiText};

const WHITE: Color = Color::srgb(1.0, 1.0, 1.0);
const OUTLINE: Option<TextOutlineSpec> = Some(TextOutlineSpec {
    width_px: 6.0,
    color_srgb: INK,
});

fn styled(name: &str, words: &str, change: impl FnOnce(&mut TextSpec)) -> UiNode {
    let mut node = text(name, words);
    change(node.text.as_mut().expect("a text"));
    node
}

/// Every line of the text on `entity`, the face last.
fn lines(app: &App, entity: Entity) -> Vec<Entity> {
    let block = get::<Children>(app, entity)[0];
    get::<Children>(app, block).to_vec()
}

fn write(app: &mut App, ui: &SpawnedUi, key: &'static str, words: &'static str) -> bool {
    let ui = ui.clone();
    let write = move |mut texts: Query<&mut UiText>| ui.set_bound_text(key, words, &mut texts);
    let found = app.world_mut().run_system_once(write).expect("a system");
    app.update();
    found
}

#[test]
fn a_text_has_the_style_of_the_design_file() {
    let mut app = app(1080, 2400);
    let ui = spawn(&mut app, component(text("Label", "Go")));
    let face = get::<UiText>(&app, ui.root).face().expect("a face");
    assert_eq!(lines(&app, ui.root), [face], "no outline, no copies");
    assert_eq!(get::<Text>(&app, face).0, "Go");
    assert_eq!(get::<TextColor>(&app, face).0, WHITE);
    let font = get::<TextFont>(&app, face);
    assert_eq!(font.font, FontSource::family("Fira Mono"));
    assert_eq!(font.font_size, FontSize::Px(24.0));
    assert_eq!(font.weight, FontWeight(700));
    assert_eq!(*get::<LineHeight>(&app, face), LineHeight::Px(30.0));
    assert_eq!(*get::<LetterSpacing>(&app, face), LetterSpacing::Px(0.48));
    let layout = get::<TextLayout>(&app, face);
    assert_eq!(
        (layout.justify, layout.linebreak),
        (Justify::Center, LineBreak::NoWrap)
    );
}

#[test]
fn an_outline_is_made_of_copies_behind_the_face() {
    let mut app = app(1080, 2400);
    let label = styled("Label", "Go", |text| text.outline = OUTLINE);
    let ui = spawn(&mut app, component(label));
    let lines = lines(&app, ui.root);
    let (face, copies) = lines.split_last().expect("lines");
    assert_eq!(copies.len(), 6);
    assert_eq!(get::<UiText>(&app, ui.root).face(), Some(*face));
    assert_eq!(get::<TextColor>(&app, *face).0, WHITE);
    let [r, g, b, a] = INK;
    let ink = Color::srgba(r, g, b, a);
    for copy in copies {
        assert_eq!(get::<Text>(&app, *copy).0, "Go");
        assert_eq!(get::<TextColor>(&app, *copy).0, ink);
        let node = get::<Node>(&app, *copy);
        let (Val::Px(x), Val::Px(y)) = (node.left, node.top) else {
            panic!("{node:?}");
        };
        let out = Vec2::new(x, y);
        assert!((out.length() - 6.0).abs() < 1e-4, "{out}");
        let shadow = get::<TextShadow>(&app, *copy);
        assert_eq!(shadow.color, ink);
        assert!(
            (out + shadow.offset + out).length() < 1e-4,
            "the other side"
        );
    }
}

#[test]
fn new_words_reach_the_outline_in_their_case() {
    let mut app = app(1080, 2400);
    let label = styled("Label", "Go", |text| {
        text.outline = OUTLINE;
        text.style.case = TextCase::Upper;
    });
    let mut card = frame("Card", [0.0, 0.0, 400.0, 200.0]);
    card.children = vec![label, bound(text("Other", "0"), "coins")];
    let ui = spawn(&mut app, component(card));
    let label = ui.by_name["Label"];
    let shown = |app: &App| -> Vec<String> {
        let lines = lines(app, label);
        lines
            .iter()
            .map(|line| get::<Text>(app, *line).0.clone())
            .collect()
    };
    assert_eq!(shown(&app), ["GO"; 7]);

    assert!(write(&mut app, &ui, "Label", "wait"), "by name");
    assert_eq!(shown(&app), ["WAIT"; 7]);
    assert!(write(&mut app, &ui, "coins", "12"), "by bind");
    let other = lines(&app, ui.binds["coins"]);
    assert_eq!(get::<Text>(&app, other[0]).0, "12");
    assert!(!write(&mut app, &ui, "Missing", "12"));
}

#[test]
fn a_tall_box_wraps_its_text() {
    let mut app = app(1080, 2400);
    let mut label = text("Label", "Two lines of text");
    label.layout = LayoutSpec::absolute(rect([0.0, 0.0, 200.0, 60.0]), default());
    let ui = spawn(&mut app, component(label));
    let face = lines(&app, ui.root)[0];
    let layout = get::<TextLayout>(&app, face);
    assert_eq!(layout.linebreak, LineBreak::WordBoundary);
}

#[test]
fn a_cut_text_ends_with_a_whole_line() {
    let mut app = app(1080, 2400);
    let mut label = styled("Label", "A lot of words on a lot of lines", |text| {
        text.auto_resize = TextAutoResize::Truncate;
    });
    label.layout = LayoutSpec::absolute(rect([0.0, 0.0, 120.0, 80.0]), default());
    let ui = spawn(&mut app, component(label));
    let block = get::<Children>(&app, ui.root)[0];
    let node = get::<Node>(&app, block);
    assert_eq!(node.max_height, px(60), "two lines of 30");
    assert_eq!(node.overflow, Overflow::clip());
}

#[test]
fn a_line_without_a_height_takes_that_of_its_font() {
    let mut app = app(1080, 2400);
    let auto = |text: &mut TextSpec| {
        text.style.line_height = LineHeightSpec::Auto;
        text.auto_resize = TextAutoResize::Truncate;
    };
    let mut label = styled("Label", "A lot of words on a lot of lines", auto);
    label.layout = LayoutSpec::absolute(rect([0.0, 0.0, 120.0, 80.0]), default());
    let ui = spawn(&mut app, component(label));
    let face = lines(&app, ui.root)[0];
    let block = get::<Children>(&app, ui.root)[0];
    let is_measured = |app: &App| {
        assert_eq!(*get::<LineHeight>(app, face), LineHeight::Px(29.0));
        assert_eq!(get::<Node>(app, block).max_height, px(58), "two lines");
    };
    is_measured(&app);

    let guess = LineHeight::RelativeToFont(1.0);
    app.world_mut().entity_mut(face).insert(guess);
    let font = Font::from_bytes(DEFAULT_FONT_DATA.to_vec());
    let _font = app.world_mut().resource_mut::<Assets<Font>>().add(font);
    app.update();
    app.update();
    is_measured(&app);
}

#[test]
fn small_capitals_come_from_the_font() {
    let mut app = app(1080, 2400);
    let label = styled("Label", "Go", |text| text.style.case = TextCase::SmallCaps);
    let ui = spawn(&mut app, component(label));
    let face = lines(&app, ui.root)[0];
    assert_eq!(get::<Text>(&app, face).0, "Go");
    let wanted = FontFeatures::builder().enable(FontFeatureTag::SMALL_CAPS);
    assert_eq!(get::<TextFont>(&app, face).font_features, wanted.build());
}
