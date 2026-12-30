//! Where the letters of a line stand. The design file aligns the letters one sees: it counts neither
//! the spaces at the end of a line nor the letter space after its last letter.

use bevy::prelude::*;
use bevy::text::{ComputedTextBlock, LetterSpacing, LineBreak, PositionedGlyph, TextLayoutInfo};
use parley::Brush;
use parley::layout::{BreakReason, Layout, Line};

/// The face of a text or a copy behind it.
#[derive(Component, Debug, Clone, Default)]
pub(crate) struct Letters {
    /// Where each letter starts on its baseline, in pixels of the screen from the corner of the text.
    pens: Vec<Vec2>,
}

impl Letters {
    pub fn pens(&self) -> &[Vec2] {
        &self.pens
    }
}

type NewLetters = (With<Letters>, Changed<TextLayoutInfo>);

/// Runs after Bevy has placed the letters, which it does anew for each change of a text.
pub(crate) fn set_letters(
    mut texts: Query<
        (
            &TextLayout,
            &LetterSpacing,
            &ComputedTextBlock,
            &mut TextLayoutInfo,
            &mut Letters,
        ),
        NewLetters,
    >,
) {
    for (layout, spacing, text, mut placed, mut letters) in &mut texts {
        let text = text.buffer();
        let spacing = pixels(spacing) * text.scale();
        let too_far = match layout.linebreak {
            LineBreak::NoWrap => text.width() - widest(text, spacing),
            _ => spacing,
        };
        let share = match layout.justify {
            Justify::Center => 0.5,
            Justify::Right => 1.0,
            _ => 0.0,
        };
        let mut places = placed.glyphs.iter_mut().map(|glyph| &mut glyph.position.x);
        for line in text.lines() {
            let shift = share * (last_space(&line, spacing) - too_far);
            shift_line(&line, shift, spacing, &mut places);
        }
        letters.pens = placed.glyphs.iter().map(pen).collect();
    }
}

fn pen(glyph: &PositionedGlyph) -> Vec2 {
    let picture = &glyph.atlas_info;
    glyph.position - 0.5 * picture.rect.size() - picture.offset
}

/// A ligature takes the letter space of each of its letters. Parley counts them all in the width of
/// the line but moves what follows by one.
fn shift_line<'a, B: Brush>(
    line: &Line<B>,
    mut shift: f32,
    spacing: f32,
    letters: &mut impl Iterator<Item = &'a mut f32>,
) {
    for run in line.runs() {
        for cluster in run.visual_clusters() {
            for x in letters.by_ref().take(cluster.glyphs().count()) {
                *x += shift;
            }
            if cluster.is_ligature_continuation() {
                shift += spacing;
            }
        }
    }
}

/// Width of the widest line, in pixels of the screen as `spacing`.
pub(crate) fn widest<B: Brush>(text: &Layout<B>, spacing: f32) -> f32 {
    let widths = text.lines().map(|line| {
        let all = line.metrics();
        all.advance - all.trailing_whitespace - last_space(&line, spacing)
    });
    widths.fold(0.0, f32::max)
}

/// The letter space that Parley counts after the last letter of a line: none before a `\n`.
fn last_space<B: Brush>(line: &Line<B>, spacing: f32) -> f32 {
    if line.break_reason() == BreakReason::Explicit {
        0.0
    } else {
        spacing
    }
}

/// In pixels of the design. A text of the design file has no other letter spacing.
pub(crate) fn pixels(spacing: &LetterSpacing) -> f32 {
    match *spacing {
        LetterSpacing::Px(spacing) => spacing,
        LetterSpacing::Rem(_) => 0.0,
    }
}
