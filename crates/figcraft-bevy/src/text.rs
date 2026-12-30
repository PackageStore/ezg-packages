//! Texts. Bevy strokes no text, so an outline is made of copies behind it.

mod letters;
mod sharp;

use std::f32::consts::PI;

use bevy::prelude::*;
use bevy::text::{FontFeatureTag, FontFeatures, FontStyle, FontWeight, LetterSpacing, LineBreak};
use bevy::ui::OverflowClipMargin;
use figcraft_bevy_schema::{
    LetterSpacingSpec, LineHeightSpec, TextAlignH, TextAlignV, TextAutoResize, TextCase, TextSpec,
    TextStyleToken,
};

use crate::color::text_ink;
use crate::line::{Baseline, NaturalLine, has_lines, line_height};
use letters::Letters;
pub(crate) use letters::{pixels, set_letters, widest};
pub(crate) use sharp::{LetterSheets, sharpen};

/// The words of a text of the design file. Change `value` to show others, outline and case included.
#[derive(Component, Debug, Clone)]
pub struct UiText {
    pub value: String,
    case: TextCase,
    /// Copies of the outline first, the face last.
    lines: Vec<Entity>,
}

impl UiText {
    /// The node with the text itself, for its `TextColor`.
    pub fn face(&self) -> Option<Entity> {
        self.lines.last().copied()
    }
}

pub(crate) fn write_texts(changed: Query<&UiText, Changed<UiText>>, mut texts: Query<&mut Text>) {
    for text in &changed {
        let words = cased(&text.value, text.case);
        for line in &text.lines {
            if let Ok(mut line) = texts.get_mut(*line)
                && line.0 != words
            {
                line.0.clone_from(&words);
            }
        }
    }
}

fn cased(words: &str, case: TextCase) -> String {
    match case {
        // The font draws small capitals itself, where it has them.
        TextCase::Original | TextCase::SmallCaps => words.into(),
        TextCase::Upper => words.to_uppercase(),
        TextCase::Lower => words.to_lowercase(),
        TextCase::Title => words
            .split_inclusive(char::is_whitespace)
            .flat_map(|word| {
                let mut letters = word.chars();
                let first = letters.next().into_iter().flat_map(char::to_uppercase);
                first.chain(letters)
            })
            .collect(),
    }
}

/// A copy of the text behind its face.
struct Copy {
    at: Vec2,
    shadow: Option<TextShadow>,
    color: Color,
}

/// Fills `entity`, the box of the text, with its lines.
pub(crate) fn spawn_text(
    commands: &mut Commands,
    entity: Entity,
    node: &mut Node,
    spec: &TextSpec,
    words: String,
    height: f32,
    opacity: f32,
) {
    align(node, spec);
    let wraps = wraps(spec, height);
    let spacing = spacing(&spec.style);
    let text = Text::new(cased(&words, spec.style.case));
    let look = (look(spec, wraps, spacing), text);
    // A line that wraps has room for the letter space after its last letter, which does not show.
    let beyond = px(if wraps { -spacing } else { 0.0 });
    let mut lines = Vec::new();
    for copy in copies(spec, opacity) {
        let node = Node {
            position_type: PositionType::Absolute,
            left: px(copy.at.x),
            right: if wraps { px(-copy.at.x) } else { auto() },
            top: px(copy.at.y),
            margin: UiRect::right(beyond),
            ..default()
        };
        let mut line = commands.spawn((node, look.clone(), TextColor(copy.color)));
        if let Some(shadow) = copy.shadow {
            line.insert(shadow);
        }
        lines.push(line.id());
    }
    let face = Node {
        margin: UiRect::right(beyond),
        ..default()
    };
    let face = commands.spawn((face, look, TextColor(text_ink(spec.color_srgb, opacity))));
    lines.push(face.id());
    if let (None, Some(shadow)) = (outline(spec), spec.style.shadow) {
        let shadow = TextShadow {
            offset: shadow.offset.into(),
            color: text_ink(shadow.color_srgb, opacity),
        };
        commands.entity(lines[lines.len() - 1]).insert(shadow);
    }
    let mut block = Node {
        display: Display::Block,
        width: if wraps { percent(100) } else { auto() },
        ..default()
    };
    let is_cut = spec.auto_resize == TextAutoResize::Truncate;
    if is_cut {
        truncate(&mut block, spec);
    }
    let block = commands
        .spawn((block, Pickable::IGNORE))
        .add_children(&lines)
        .id();
    if spec.style.line_height == LineHeightSpec::Auto {
        for line in &lines {
            commands.entity(*line).insert(NaturalLine);
        }
    }
    commands.entity(lines[lines.len() - 1]).insert(Baseline {
        block,
        trim: spec.leading_trim,
        cut: is_cut.then_some(height),
        is_hugged: spec.auto_resize == TextAutoResize::WidthAndHeight,
    });
    commands.entity(entity).add_child(block).insert(UiText {
        value: words,
        case: spec.style.case,
        lines,
    });
}

fn align(node: &mut Node, spec: &TextSpec) {
    node.justify_content = match spec.align_h {
        TextAlignH::Left | TextAlignH::Justified => JustifyContent::FlexStart,
        TextAlignH::Center => JustifyContent::Center,
        TextAlignH::Right => JustifyContent::FlexEnd,
    };
    node.align_items = match spec.align_v {
        TextAlignV::Top => AlignItems::FlexStart,
        TextAlignV::Middle => AlignItems::Center,
        TextAlignV::Bottom => AlignItems::FlexEnd,
    };
}

/// A box of one line stays on one line: Bevy measures letters a little differently, and a word that
/// is a fraction of a pixel too wide would go to the next line.
fn wraps(spec: &TextSpec, height: f32) -> bool {
    match spec.auto_resize {
        TextAutoResize::WidthAndHeight => false,
        TextAutoResize::Height => true,
        TextAutoResize::None | TextAutoResize::Truncate => has_lines(spec, height),
    }
}

/// Cuts off what does not fit, by whole lines. Bevy writes no `…` in its place.
fn truncate(block: &mut Node, spec: &TextSpec) {
    let outline = outline(spec).map_or(0.0, |(width, _)| width);
    block.max_width = percent(100);
    block.overflow = Overflow::clip();
    block.overflow_clip_margin = OverflowClipMargin::border_box().with_margin(outline);
}

fn spacing(style: &TextStyleToken) -> f32 {
    match style.letter_spacing {
        LetterSpacingSpec::Pixels(spacing) => spacing,
        LetterSpacingSpec::Percent(share) => share / 100.0 * style.font_size,
    }
}

fn look(spec: &TextSpec, wraps: bool, spacing: f32) -> impl Bundle + Clone + use<> {
    let style = &spec.style;
    let justify = match spec.align_h {
        TextAlignH::Left => Justify::Left,
        TextAlignH::Center => Justify::Center,
        TextAlignH::Right => Justify::Right,
        TextAlignH::Justified => Justify::Justified,
    };
    let linebreak = if wraps {
        LineBreak::WordBoundary
    } else {
        LineBreak::NoWrap
    };
    (
        font(style),
        LetterSpacing::Px(spacing),
        line_height(style),
        TextLayout::new(justify, linebreak),
        Letters::default(),
        Pickable::IGNORE,
    )
}

/// The family is found by name among the fonts the game has loaded.
fn font(style: &TextStyleToken) -> TextFont {
    let (weight, slant) = face(&style.font_style);
    let mut features = FontFeatures::builder();
    if !style.kern_enabled {
        features = features.set(FontFeatureTag::new(b"kern"), 0);
    }
    if style.case == TextCase::SmallCaps {
        features = features.enable(FontFeatureTag::SMALL_CAPS);
    }
    TextFont {
        font: FontSource::family(style.font_family.as_str()),
        font_size: FontSize::Px(style.font_size),
        weight,
        style: slant,
        font_features: features.build(),
        ..default()
    }
}

/// `Semi Bold Italic` is weight 600, slanted.
fn face(name: &str) -> (FontWeight, FontStyle) {
    let name = name.to_lowercase().replace([' ', '-', '_'], "");
    let weight = name.trim_end_matches("italic").trim_end_matches("oblique");
    let slant = if weight.len() < name.len() {
        FontStyle::Italic
    } else {
        FontStyle::Normal
    };
    let weight = match weight {
        "thin" | "hairline" => 100,
        "extralight" | "ultralight" => 200,
        "light" => 300,
        "medium" => 500,
        "semibold" | "demibold" => 600,
        "bold" => 700,
        "extrabold" | "ultrabold" => 800,
        "black" | "heavy" => 900,
        _ => 400,
    };
    (FontWeight(weight), slant)
}

/// Width and colour of the outline, when it shows.
fn outline(spec: &TextSpec) -> Option<(f32, [f32; 4])> {
    let outline = spec.outline.or(spec.style.outline)?;
    (outline.width_px > 0.0).then_some((outline.width_px, outline.color_srgb))
}

/// Whether the letters cover a part of what the text draws, which would show through them in a fade.
pub(crate) fn is_pile(spec: &TextSpec) -> bool {
    outline(spec).is_some() || spec.style.shadow.is_some()
}

/// The outline, over the shadow it throws.
fn copies(spec: &TextSpec, opacity: f32) -> Vec<Copy> {
    let Some((width, srgb)) = outline(spec) else {
        return Vec::new();
    };
    let shadow = spec.style.shadow;
    let shadow = shadow.map(|shadow| (Vec2::from(shadow.offset), shadow.color_srgb));
    let rings = shadow.into_iter().chain([(Vec2::ZERO, srgb)]);
    rings
        .flat_map(|(at, srgb)| ring(at, width, text_ink(srgb, opacity)))
        .collect()
}

/// Copies all around the text at half the price: every copy also throws a shadow to the opposite
/// side. A wide outline takes more of them, or the sharp corners of the letters show steps.
fn ring(center: Vec2, width: f32, color: Color) -> impl Iterator<Item = Copy> {
    let copies = 6 * (width / 8.0).ceil() as usize;
    (0..copies).map(move |i| {
        let out = Vec2::from_angle(i as f32 * PI / copies as f32) * width;
        Copy {
            at: center + out,
            shadow: Some(TextShadow {
                offset: -2.0 * out,
                color,
            }),
            color,
        }
    })
}
