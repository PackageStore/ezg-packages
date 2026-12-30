//! Where the lines of a text stand in their box.

mod common;

use bevy::prelude::*;
use bevy::text::ComputedTextBlock;
use common::*;
use figcraft_bevy::UiText;
use figcraft_bevy::schema::*;

const BOX: f32 = 101.5;

fn label(name: &str, change: impl FnOnce(&mut TextSpec)) -> UiNode {
    let mut node = text(name, "Go");
    node.layout = LayoutSpec::absolute(rect([10.0, 20.5, 200.0, BOX]), default());
    change(node.text.as_mut().expect("a text"));
    node
}

fn face(app: &App, text: Entity) -> Entity {
    get::<UiText>(app, text).face().expect("a face")
}

/// What the font and the lines of a text measure, in pixels of the design.
struct Set {
    /// Baselines of the first and of the last line below the top edge of the box.
    baselines: [f32; 2],
    ascent: f32,
    descent: f32,
    capital: f32,
    line: f32,
    lines: f32,
}

fn set(app: &App, text: Entity) -> Set {
    let face = face(app, text);
    let layout = get::<ComputedTextBlock>(app, face).buffer();
    let scale = layout.scale();
    let above = exact_place(app, face)[1] - exact_place(app, text)[1];
    let lines: Vec<_> = layout.lines().map(|line| *line.metrics()).collect();
    let run = layout.lines().next().and_then(|line| line.runs().next());
    let capital = run.and_then(|run| run.metrics().cap_height);
    let baseline = |line: usize| (above + lines[line].baseline) / scale;
    Set {
        baselines: [baseline(0), baseline(lines.len() - 1)],
        ascent: lines[0].ascent / scale,
        descent: lines[0].descent / scale,
        capital: capital.expect("a font with capitals") / scale,
        line: lines[0].line_height / scale,
        lines: lines.len() as f32,
    }
}

/// The baselines FigCraft draws at, measured in its own pictures.
fn drawn(set: &Set, trim: LeadingTrim, share: f32) -> [f32; 2] {
    let run = (set.lines - 1.0) * set.line;
    let (above, below) = match trim {
        LeadingTrim::CapHeight => (set.capital, 0.0),
        LeadingTrim::None => {
            let gap = 0.5 * (set.line - set.ascent - set.descent);
            (gap + set.ascent, gap + set.descent)
        }
    };
    let first = share * (BOX - above - run - below) + above;
    [first, first + run]
}

/// Every trim, edge, line height and number of lines. `slack` is in pixels of the design.
#[track_caller]
fn assert_baselines(window: [u32; 2], slack: f32) {
    let heights = [
        LineHeightSpec::Auto,
        LineHeightSpec::Pixels(30.0),
        LineHeightSpec::Percent(150.0),
    ];
    let edges = [
        (TextAlignV::Top, 0.0),
        (TextAlignV::Middle, 0.5),
        (TextAlignV::Bottom, 1.0),
    ];
    let mut cases = Vec::new();
    let mut labels = Vec::new();
    for trim in [LeadingTrim::None, LeadingTrim::CapHeight] {
        for height in heights {
            for (align, share) in edges {
                for words in ["Go", "Go\nGo"] {
                    let name = format!("{trim:?} {height:?} {align:?} {words:?}");
                    labels.push(label(&name, |text| {
                        text.characters = words.into();
                        text.leading_trim = trim;
                        text.align_v = align;
                        text.style.line_height = height;
                    }));
                    cases.push((name, trim, share));
                }
            }
        }
    }
    let mut app = app(window[0], window[1]);
    let ui = spawn(&mut app, screen(labels));
    for (name, trim, share) in cases {
        let set = set(&app, ui.by_name[&name]);
        let wanted = drawn(&set, trim, share);
        let is_near = |i: usize| (set.baselines[i] - wanted[i]).abs() <= slack;
        assert!(
            is_near(0) && is_near(1),
            "{name}: {:?} for {wanted:?}",
            set.baselines
        );
    }
}

#[test]
fn a_baseline_stands_where_the_font_has_it() {
    assert_baselines([1080, 2400], 0.01);
}

/// A phone of 720 pixels: Bevy measures lines there in whole pixels of the screen.
#[test]
fn a_baseline_keeps_its_place_on_a_smaller_screen() {
    assert_baselines([720, 1600], 1.0 / (720.0 / 1080.0));
}

#[test]
fn a_box_that_hugs_a_trimmed_line_is_as_high_as_a_capital() {
    let mut label = label("Label", |text| {
        text.leading_trim = LeadingTrim::CapHeight;
        text.auto_resize = TextAutoResize::WidthAndHeight;
    });
    label.layout = LayoutSpec::FlowItem {
        width_sizing: AxisSizing::Hug,
        height_sizing: AxisSizing::Hug,
        limits: SizeLimits::default(),
        rect: rect([0.0, 0.0, 30.0, 16.0]),
    };
    let mut app = app(1080, 2400);
    let ui = spawn(&mut app, component(label));
    let set = set(&app, ui.root);
    let height = exact_place(&app, ui.root)[3];
    assert!((height - set.capital).abs() < 0.01, "{height}");
    assert!((set.baselines[0] - height).abs() < 0.01);
}

#[test]
fn the_outline_moves_with_the_face() {
    let outlined = label("Label", |text| {
        text.leading_trim = LeadingTrim::CapHeight;
        text.outline = Some(TextOutlineSpec {
            width_px: 6.0,
            color_srgb: INK,
        });
    });
    let mut app = app(1080, 2400);
    let ui = spawn(&mut app, screen(vec![outlined]));
    let block = get::<Children>(&app, ui.by_name["Label"])[0];
    let lines = get::<Children>(&app, block);
    let (face, copies) = lines.split_last().expect("lines");
    let [x, y, ..] = exact_place(&app, *face);
    assert_eq!(copies.len(), 6);
    for copy in copies {
        let [copy_x, copy_y, ..] = exact_place(&app, *copy);
        let out = Vec2::new(copy_x - x, copy_y - y).length();
        assert!((out - 6.0).abs() < 0.01, "{out}");
    }
}

#[test]
fn a_cut_box_holds_the_lines_whose_letters_fit() {
    // Lines of 30 and capitals of 17: the letters of two lines are 47 high.
    for (height, wanted) in [(46.0, 30), (48.0, 60), (76.0, 60), (78.0, 90)] {
        let mut cut = label("Label", |text| {
            text.characters = "A lot of words on a lot of lines".into();
            text.leading_trim = LeadingTrim::CapHeight;
            text.auto_resize = TextAutoResize::Truncate;
        });
        cut.layout = LayoutSpec::absolute(rect([0.0, 0.0, 120.0, height]), default());
        let mut app = app(1080, 2400);
        let ui = spawn(&mut app, component(cut));
        let block = get::<Children>(&app, ui.root)[0];
        let max = get::<Node>(&app, block).max_height;
        assert_eq!(max, px(wanted), "{height}");
    }
}
