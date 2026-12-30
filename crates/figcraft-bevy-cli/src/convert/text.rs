//! Words of a text layer and the style they are set in.

use anyhow::Result;
use figcraft_bevy_schema::{
    LetterSpacingSpec, TextAutoResize, TextOutlineSpec, TextShadowSpec, TextSpec, TextStyleToken,
};

use super::{Converter, named, named_or_default};
use crate::raw::{RawNode, RawTextStyle};
use crate::resolve::Layer;

pub fn style_token(id: &str, name: &str, style: &RawTextStyle) -> Result<TextStyleToken> {
    Ok(TextStyleToken {
        id: id.to_string(),
        name: name.to_string(),
        font_family: style.font_family.clone(),
        font_style: style.font_style.clone(),
        font_size: style.font_size,
        line_height: style.line_height,
        letter_spacing: style
            .letter_spacing
            .unwrap_or(LetterSpacingSpec::Pixels(0.0)),
        case: named_or_default(&style.case)?,
        kern_enabled: true,
        outline: None,
        shadow: None,
    })
}

impl Converter<'_> {
    pub(super) fn text(&mut self, layer: &Layer) -> Result<TextSpec> {
        let node = &layer.node;
        let raw_style = node.style.clone().unwrap_or_default();
        let shared = raw_style.style_id.as_deref().unwrap_or_default();
        let mut entries = self.archive.document.styles.iter();
        let entry = entries.find(|entry| entry.id == shared);
        let name = entry.map_or("", |entry| entry.name.as_str());
        let mut style = style_token(shared, name, &raw_style)?;
        style.shadow = shadow(node);
        self.fonts
            .insert(format!("{} {}", style.font_family, style.font_style));
        let trim = named_or_default(node.leading_trim.as_deref().unwrap_or_default());
        self.note_lost_text(node, &raw_style, trim.is_err());
        let fill = node.fills.iter().flatten().rfind(|fill| fill.visible);
        Ok(TextSpec {
            characters: node.characters.clone().unwrap_or_default(),
            style,
            align_h: named_or_default(node.align_h.as_deref().unwrap_or_default())?,
            align_v: named_or_default(node.align_v.as_deref().unwrap_or_default())?,
            leading_trim: trim.unwrap_or_default(),
            auto_resize: match node.auto_resize.as_deref() {
                None => TextAutoResize::WidthAndHeight,
                Some(name) => named(name)?,
            },
            color_srgb: fill.and_then(|fill| fill.solid()).unwrap_or_default(),
            outline: outline(node),
        })
    }

    fn note_lost_text(&mut self, node: &RawNode, style: &RawTextStyle, is_trim_unknown: bool) {
        let mut fills = node.fills.iter().flatten().filter(|fill| fill.visible);
        let lost = [
            (
                "small capitals: only a font that has them shows them",
                style.case == "smallCaps",
            ),
            (
                "text decoration",
                !matches!(style.decoration.as_str(), "" | "none"),
            ),
            (
                "text cut off without its ellipsis",
                node.auto_resize.as_deref() == Some("truncate"),
            ),
            (
                "gradient or picture on a text",
                fills.any(|fill| fill.solid().is_none()),
            ),
            ("leading trim of an unknown kind", is_trim_unknown),
        ];
        self.notes.add_all(node, &lost);
    }
}

/// The part of the stroke that shows around the letters.
fn outline(node: &RawNode) -> Option<TextOutlineSpec> {
    let paint = node.strokes.iter().flatten().rfind(|paint| paint.visible)?;
    let width_px = node.stroke.as_ref()?.outset() as f32;
    let color_srgb = paint.solid()?;
    (width_px > 0.0).then_some(TextOutlineSpec {
        width_px,
        color_srgb,
    })
}

fn shadow(node: &RawNode) -> Option<TextShadowSpec> {
    let effects = node.effects.iter().flatten();
    let shadow = effects
        .filter(|effect| effect.is_seen())
        .find(|effect| effect.effect_type == "dropShadow")?;
    Some(TextShadowSpec {
        offset: shadow.offset,
        blur: shadow.radius,
        color_srgb: shadow.color.srgb(1.0),
    })
}
