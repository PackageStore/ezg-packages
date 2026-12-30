//! Where the letters of a line stand, with letter spacing and without.

mod common;

use bevy::prelude::*;
use bevy::text::{ComputedTextBlock, PositionedGlyph, TextLayoutInfo};
use common::*;
use figcraft_bevy::UiText;
use figcraft_bevy::schema::*;

/// Baloo 2 with the letters of the tests: it has a ligature `fi`.
const BALOO: &[u8] = include_bytes!("fonts/Baloo2-subset.ttf");
/// Width of every letter of Fira Mono at 20 pixels.
const LETTER: f32 = 12.0;
/// A letter stands on the nearest quarter of a pixel.
const SNAP: f32 = 0.125;
const ALIGNS: [(TextAlignH, f32); 3] = [
    (TextAlignH::Left, 0.0),
    (TextAlignH::Center, 0.5),
    (TextAlignH::Right, 1.0),
];

fn label(words: &str, size: [f32; 2], align: TextAlignH, spacing: f32) -> UiNode {
    let mut node = text("Label", words);
    node.layout = LayoutSpec::absolute(rect([10.0, 20.0, size[0], size[1]]), default());
    let spec = node.text.as_mut().expect("a text");
    spec.align_h = align;
    spec.style.font_size = 20.0;
    spec.style.letter_spacing = LetterSpacingSpec::Pixels(spacing);
    node
}

fn baloo(words: &str, style: &str, font_size: f32, spacing: f32) -> UiNode {
    let mut node = label(words, [720.0, 180.0], TextAlignH::Center, spacing);
    let spec = node.text.as_mut().expect("a text");
    spec.style.font_family = "Baloo 2".into();
    spec.style.font_style = style.into();
    spec.style.font_size = font_size;
    spec.style.line_height = LineHeightSpec::Percent(100.0);
    spec.leading_trim = LeadingTrim::CapHeight;
    node
}

/// Line and left end of each letter of `line`, a node of a text, from the left edge of the text.
fn letters(app: &App, text: Entity, line: Entity) -> Vec<(u32, f32)> {
    let left = exact_place(app, line)[0] - exact_place(app, text)[0];
    let glyphs = get::<TextLayoutInfo>(app, line).glyphs.iter();
    let place = |glyph: &PositionedGlyph| {
        let picture = &glyph.atlas_info;
        glyph.position.x - 0.5 * picture.rect.width() - picture.offset.x
    };
    glyphs
        .map(|glyph| (glyph.line_index, left + place(glyph)))
        .collect()
}

fn drawn(node: UiNode) -> Vec<f32> {
    let mut app = app(1080, 2400);
    let font = Font::from_bytes(BALOO.to_vec());
    let _font = app.world_mut().resource_mut::<Assets<Font>>().add(font);
    app.update();
    let ui = spawn(&mut app, screen(vec![node]));
    let label = ui.by_name["Label"];
    let face = get::<UiText>(&app, label).face().expect("a face");
    let letters = letters(&app, label, face);
    letters.into_iter().map(|(_, x)| x).collect()
}

#[track_caller]
fn assert_near(found: &[f32], wanted: &[f32], slack: f32) {
    let is_near = |(a, b): (&f32, &f32)| (a - b).abs() <= slack;
    let is_same = found.len() == wanted.len() && found.iter().zip(wanted).all(is_near);
    assert!(is_same, "{found:?} for {wanted:?}");
}

/// The words of each line, without the spaces at its end.
fn lines(app: &App, face: Entity) -> Vec<String> {
    let words = &get::<Text>(app, face).0;
    let layout = get::<ComputedTextBlock>(app, face).buffer();
    let lines = layout.lines().map(|line| &words[line.text_range()]);
    lines.map(|line| line.trim_end().to_string()).collect()
}

/// Each line of `text`, on its face and on its outline, is aligned by the letters one sees.
#[track_caller]
fn assert_aligned(app: &App, text: Entity, share: f32, spacing: f32) {
    let face = get::<UiText>(app, text).face().expect("a face");
    let room = exact_place(app, text)[2];
    let block = get::<ChildOf>(app, face).parent();
    for (i, words) in lines(app, face).iter().enumerate() {
        let count = words.chars().count() as f32;
        let width = count * LETTER + (count - 1.0) * spacing;
        for copy in get::<Children>(app, block) {
            let mut on_line = letters(app, text, *copy).into_iter();
            let first = on_line.find(|(line, _)| *line == i as u32);
            let out = exact_place(app, *copy)[0] - exact_place(app, face)[0];
            let found = first.expect("a letter").1 - out;
            let wanted = share * (room - width);
            let error = (found - wanted).abs();
            assert!(
                error < 0.01 + SNAP,
                "{words:?} at {found} for {wanted}, {share}"
            );
        }
    }
}

/// The places of the letters in FigCraft's own drawing.
#[test]
fn a_ligature_takes_the_letter_space_of_each_of_its_letters() {
    let near = drawn(baloo("first", "Bold", 40.0, 0.0));
    let apart = drawn(baloo("first", "Bold", 40.0, 4.0));
    let from_first = |all: &[f32]| -> Vec<f32> { all.iter().map(|x| x - all[0]).collect() };
    let slack = 0.06 + 2.0 * SNAP;
    assert_near(&from_first(&near), &[0.0, 27.72, 43.87, 63.13], slack);
    assert_near(&from_first(&apart), &[0.0, 35.72, 55.87, 79.13], slack);
}

#[test]
fn a_large_line_stands_where_the_design_file_has_it() {
    let found = drawn(baloo("FIGHT!", "ExtraBold", 200.0, 4.0));
    let wanted = [47.46, 157.71, 222.65, 359.46, 497.84, 612.97];
    // Bevy takes the widths of the letters in whole units of the font.
    assert_near(&found, &wanted, 0.12 + SNAP);
}

#[test]
fn every_line_is_aligned_by_the_letters_one_sees() {
    let texts = [
        ("Go\nthere\nnow", [201.5, 120.0], 3),
        ("Go there and back\nnow", [150.0, 120.0], 3),
        ("Go there", [201.5, 30.0], 1),
        ("there\nGo", [201.5, 30.0], 2),
    ];
    for spacing in [0.0, 5.3, -1.5] {
        for (align, share) in ALIGNS {
            for (words, size, count) in texts {
                let mut node = label(words, size, align, spacing);
                node.text.as_mut().expect("a text").outline = Some(TextOutlineSpec {
                    width_px: 6.0,
                    color_srgb: INK,
                });
                let mut app = app(1080, 2400);
                let ui = spawn(&mut app, screen(vec![node]));
                let text = ui.by_name["Label"];
                let face = get::<UiText>(&app, text).face().expect("a face");
                assert_eq!(lines(&app, face).len(), count, "{words:?} {spacing}");
                assert_aligned(&app, text, share, spacing);

                let mut shown = app.world_mut().get_mut::<UiText>(text).expect("a text");
                shown.value = "On\nand on".into();
                app.update();
                assert_eq!(lines(&app, face), ["On", "and on"]);
                assert_aligned(&app, text, share, spacing);
                app.update();
                assert_aligned(&app, text, share, spacing);
            }
        }
    }
}

#[test]
fn a_box_that_hugs_its_lines_is_whole_pixels_wide() {
    for (align, share) in ALIGNS {
        let mut node = label("Go\nthere", [0.0, 0.0], align, 5.3);
        node.text.as_mut().expect("a text").auto_resize = TextAutoResize::WidthAndHeight;
        node.layout = LayoutSpec::FlowItem {
            width_sizing: AxisSizing::Hug,
            height_sizing: AxisSizing::Hug,
            limits: SizeLimits::default(),
            rect: rect([0.0, 0.0, 82.0, 60.0]),
        };
        let mut app = app(1080, 2400);
        let ui = spawn(&mut app, component(node));
        // Five letters and the four spaces between them are 81.2 wide.
        assert_near(&[exact_place(&app, ui.root)[2]], &[82.0], 0.01);
        let face = get::<UiText>(&app, ui.root).face().expect("a face");
        let letters = letters(&app, ui.root, face);
        assert_near(
            &[letters[0].1, letters[2].1],
            &[share * 51.9, 0.0],
            0.01 + SNAP,
        );
    }
}

#[test]
fn words_fit_on_a_line_without_their_last_letter_space() {
    // Eight letters and the seven spaces between them.
    let width = 8.0 * LETTER + 7.0 * 5.0;
    for (room, count) in [(width + 0.1, 1), (width - 0.1, 2)] {
        let node = label("Go there", [room, 90.0], TextAlignH::Center, 5.0);
        let mut app = app(1080, 2400);
        let ui = spawn(&mut app, screen(vec![node]));
        let face = get::<UiText>(&app, ui.by_name["Label"]).face();
        assert_eq!(lines(&app, face.expect("a face")).len(), count, "{room}");
    }
}
