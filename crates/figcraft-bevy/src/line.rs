//! Heights of lines and where they stand. A text without a line height of its own takes the one of
//! its font.

use bevy::prelude::*;
use bevy::text::{ComputedTextBlock, FontCx, LetterSpacing, LineBreak, LineHeight};
use figcraft_bevy_schema::{LeadingTrim, LineHeightSpec, TextSpec, TextStyleToken};
use parley::{LayoutContext, StyleProperty};

use crate::text::{pixels, widest};

/// Line height in font sizes, as long as the font is not here to be measured.
const LINE: f32 = 1.2;
/// Height of the capitals in font sizes, as long as the font is not here to be measured.
const CAPITAL: f32 = 0.6;

/// A text whose lines are as high as its font wants them.
#[derive(Component, Debug, Clone, Copy)]
pub(crate) struct NaturalLine;

type NewFont = (With<NaturalLine>, Changed<TextFont>);

/// The face of a text, which sets where the block of its lines stands.
#[derive(Component, Debug, Clone, Copy)]
pub(crate) struct Baseline {
    pub block: Entity,
    pub trim: LeadingTrim,
    /// Height of the box that cuts the text off after a whole line.
    pub cut: Option<f32>,
    /// Whether the box is as wide as the widest line: FigCraft makes that a whole number of pixels.
    pub is_hugged: bool,
}

type NewLines = Changed<ComputedTextBlock>;
type Face = (
    &'static Baseline,
    &'static ComputedTextBlock,
    &'static TextLayout,
    &'static LetterSpacing,
);

pub(crate) fn line_height(style: &TextStyleToken) -> LineHeight {
    match style.line_height {
        LineHeightSpec::Auto => LineHeight::RelativeToFont(LINE),
        LineHeightSpec::Pixels(height) => LineHeight::Px(height),
        LineHeightSpec::Percent(share) => LineHeight::RelativeToFont(share / 100.0),
    }
}

/// Whether a box of `height` has room for more than one line of `spec`.
pub(crate) fn has_lines(spec: &TextSpec, height: f32) -> bool {
    let size = spec.style.font_size;
    let line = match line_height(&spec.style) {
        LineHeight::Px(height) => height,
        LineHeight::RelativeToFont(share) => share * size,
    };
    let last = match spec.leading_trim {
        LeadingTrim::None => line,
        LeadingTrim::CapHeight => CAPITAL * size,
    };
    height >= line + last
}

/// Height of the lines of `line` pixels that fit into `height`, one at least.
fn whole_lines(height: f32, line: f32) -> Val {
    px(line * (height / line).floor().max(1.0))
}

/// Runs between the arrival of a font, which marks its texts as changed, and their layout.
pub(crate) fn measure(
    files: Res<Assets<Font>>,
    mut fonts: ResMut<FontCx>,
    mut layouts: Local<LayoutContext<()>>,
    mut texts: Query<(&TextFont, &mut LineHeight), NewFont>,
) {
    for (font, mut line_height) in &mut texts {
        let Some(share) = share_of(font, &files, &mut fonts, &mut layouts) else {
            continue;
        };
        let FontSize::Px(size) = font.font_size else {
            *line_height = LineHeight::RelativeToFont(share);
            continue;
        };
        // FigCraft draws lines of whole pixels.
        *line_height = LineHeight::Px((share * size).round());
    }
}

/// Moves the lines to where the design file has them. Runs between their measure and their layout.
pub(crate) fn set_baselines(faces: Query<Face, NewLines>, mut blocks: Query<&mut Node>) {
    for (face, text, layout, spacing) in &faces {
        let Ok(mut block) = blocks.get_mut(face.block) else {
            continue;
        };
        let Some(Room { top, bottom, line }) = Room::of(text.buffer(), face.trim) else {
            continue;
        };
        let mut wanted = block.clone();
        wanted.margin.top = px(top);
        wanted.margin.bottom = px(bottom);
        if layout.linebreak == LineBreak::NoWrap {
            wanted.margin.right = px(beside(text.buffer(), pixels(spacing), face.is_hugged));
        }
        if let Some(height) = face.cut {
            wanted.max_height = whole_lines(height - top - bottom, line);
        }
        block.set_if_neq(wanted);
    }
}

/// Room to the right of a text that does not wrap. Its node is too wide by the letter space after the
/// last letter and by what is missing to a whole pixel of the screen.
fn beside<B: parley::Brush>(text: &parley::Layout<B>, spacing: f32, is_hugged: bool) -> f32 {
    let scale = text.scale();
    let width = widest(text, spacing * scale) / scale;
    let width = if is_hugged { width.ceil() } else { width };
    width - text.full_width().ceil() / scale
}

/// Room above and below the lines of a text, less than none where they stand out of their box.
struct Room {
    top: f32,
    bottom: f32,
    line: f32,
}

impl Room {
    /// Bevy sets a baseline on a whole pixel of the screen, FigCraft where the font has it. `None`
    /// as long as the font is not here.
    fn of<B: parley::Brush>(text: &parley::Layout<B>, trim: LeadingTrim) -> Option<Self> {
        let first = text.lines().next()?;
        let capital = first.runs().next()?.metrics().cap_height;
        let line = first.metrics();
        let (above, below) = match (trim, capital) {
            (LeadingTrim::CapHeight, Some(capital)) => (capital, 0.0),
            _ => {
                let gap = 0.5 * line.leading;
                (line.ascent + gap, line.descent + gap)
            }
        };
        let scale = text.scale();
        Some(Self {
            top: (above - line.baseline) / scale,
            bottom: (below - (line.line_height - line.baseline)) / scale,
            line: line.line_height / scale,
        })
    }
}

/// Ascent, descent and line gap of `font` in font sizes. `None` as long as it is not here.
fn share_of(
    font: &TextFont,
    files: &Assets<Font>,
    fonts: &mut FontCx,
    layouts: &mut LayoutContext<()>,
) -> Option<f32> {
    let family = font.font.resolve_font_family(files).ok()?;
    let any = "x";
    let mut builder = layouts.ranged_builder(fonts, any, 1.0, false);
    builder.push_default(StyleProperty::FontFamily(family));
    builder.push_default(StyleProperty::FontWeight(font.weight.into()));
    builder.push_default(StyleProperty::FontStyle(font.style.into()));
    builder.push_default(StyleProperty::FontSize(1.0));
    let natural = parley::LineHeight::MetricsRelative(1.0);
    builder.push_default(StyleProperty::LineHeight(natural));
    let mut layout = builder.build(any);
    layout.break_all_lines(None);
    let line = layout.lines().next()?;
    let run = line.runs().next()?;
    Some(run.metrics().line_height)
}
