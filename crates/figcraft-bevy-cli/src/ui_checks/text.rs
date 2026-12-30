//! Texts: how small they are, and what they stand on.

use anyhow::{Context, Result, ensure};
use figcraft_bevy_schema::{contrast_ratio, srgb_to_hex};

use super::tree::{Screen, Shown};
use super::{Check, Options, Report};
use crate::raw::{RawDocument, RawFill, RawNode};

/// WCAG 2.x, level AA.
pub const DEFAULT_CONTRAST: f32 = 4.5;
/// What is more see-through is a veil: what it covers still shows.
const OPAQUE: f32 = 0.99;

#[derive(Debug, Clone, PartialEq)]
pub enum TextColor {
    Rgb([u8; 3]),
    /// Name of a colour variable. Its first mode counts.
    Variable(String),
}

/// Texts of this colour need this contrast with their ground.
#[derive(Debug, Clone, PartialEq)]
pub struct TextContrast {
    pub color: TextColor,
    pub min_ratio: f32,
}

#[derive(Default)]
pub struct PlateOptions {
    pub contrasts: Vec<TextContrast>,
    /// Components drawn as a picture or a 9-slice, so without a colour to measure, that are dark enough for the texts.
    pub dark_plates: Vec<String>,
    /// Components that may not stand on another one: the layer, then its ground.
    pub forbidden: Vec<(String, String)>,
}

/// The options with their colours looked up.
pub struct PlateRules<'a> {
    inks: Vec<Ink>,
    options: &'a PlateOptions,
}

struct Ink {
    name: String,
    rgb: [f32; 3],
    min_ratio: f32,
}

pub fn font_size(screen: &Screen, smallest_allowed: f32, report: &mut Report) {
    for (index, layer) in screen.layers.iter().enumerate() {
        let Some(smallest) = smallest_size(&layer.node).filter(|_| layer.is_text()) else {
            continue;
        };
        report.seen += 1;
        if smallest < smallest_allowed {
            let words = layer.words();
            let says = format!("{words:?} is {smallest} px, the smallest is {smallest_allowed}");
            report.add(screen, index, says);
        }
    }
}

/// Of the text and of every part with a style of its own.
fn smallest_size(node: &RawNode) -> Option<f32> {
    let runs = node.runs.iter().flatten().map(|run| &run.style);
    let sizes = node.style.iter().chain(runs).map(|style| style.font_size);
    sizes.reduce(f32::min)
}

impl<'a> PlateRules<'a> {
    /// Empty when the check is not asked for.
    pub fn new(document: &RawDocument, options: &'a Options) -> Result<Self> {
        let is_asked = options.checks.contains(&Check::TextOnPlate);
        let options = &options.plates;
        let has_rule = !options.contrasts.is_empty() || !options.forbidden.is_empty();
        ensure!(
            has_rule || !is_asked,
            "text-on-plate has nothing to check: give --text-contrast or --forbid-on"
        );
        let contrasts = options.contrasts.iter().filter(|_| is_asked);
        Ok(Self {
            inks: contrasts
                .map(|contrast| Ink::new(document, contrast))
                .collect::<Result<_>>()?,
            options,
        })
    }
}

impl Ink {
    fn new(document: &RawDocument, contrast: &TextContrast) -> Result<Self> {
        let (name, rgb) = match &contrast.color {
            TextColor::Rgb(rgb) => {
                let rgb = rgb.map(|channel| f32::from(channel) / 255.0);
                (hex(rgb), rgb)
            }
            TextColor::Variable(name) => (name.clone(), variable(document, name)?),
        };
        Ok(Self {
            name,
            rgb,
            min_ratio: contrast.min_ratio,
        })
    }

    fn is_of(&self, layer: &Shown) -> bool {
        layer.is_text() && top_color(layer).is_some_and(|rgb| hex(rgb) == hex(self.rgb))
    }

    /// What is wrong with the ground of a text of this colour.
    fn fault(&self, ground: Option<&Shown>, dark_plates: &[String]) -> Option<String> {
        let Some(ground) = ground else {
            return Some("no plate".into());
        };
        let kind = &ground.kind;
        let Some(color) = ground_color(ground) else {
            let is_dark = dark_plates.contains(kind);
            return (!is_dark).then(|| format!("{kind}, which is no --dark-plate"));
        };
        let (ratio, min_ratio) = (contrast_ratio(self.rgb, color), self.min_ratio);
        (ratio < min_ratio)
            .then(|| format!("{kind} with a contrast of {ratio:.2}, the lowest is {min_ratio}"))
    }
}

fn variable(document: &RawDocument, name: &str) -> Result<[f32; 3]> {
    let tokens = document.token_set()?;
    let mut colors = tokens.collections.iter().flat_map(|it| &it.colors);
    let token = colors
        .find(|token| token.name == name)
        .with_context(|| format!("the design has no colour variable {name:?}"))?;
    let [r, g, b, _] = token.srgb;
    Ok([r, g, b])
}

pub fn text_on_plate(screen: &Screen, rules: &PlateRules, report: &mut Report) {
    let PlateOptions {
        dark_plates,
        forbidden,
        ..
    } = rules.options;
    for (index, layer) in screen.layers.iter().enumerate() {
        for ink in rules.inks.iter().filter(|ink| ink.is_of(layer)) {
            report.seen += 1;
            if let Some(on) = ink.fault(ground(screen, index), dark_plates) {
                let says = format!("{:?} in {} stands on {on}", layer.words(), ink.name);
                report.add(screen, index, says);
            }
        }
        let grounds = forbidden.iter().filter(|(of, _)| *of == layer.kind);
        let grounds: Vec<_> = grounds.map(|(_, ground)| ground).collect();
        if grounds.is_empty() {
            continue;
        }
        report.seen += 1;
        let below = ground(screen, index).map(|ground| &ground.kind);
        if let Some(kind) = below.filter(|kind| grounds.contains(kind)) {
            report.add(screen, index, format!("{} stands on {kind}", layer.kind));
        }
    }
}

/// What the middle of a layer stands on: the last layer painted before it there that nothing shows through.
fn ground(screen: &Screen, index: usize) -> Option<&Shown> {
    let middle = screen.layers[index].visible.center();
    let below = screen.layers[..index].iter();
    below
        .rev()
        .find(|layer| layer.visible.contains(middle) && covers(layer))
}

fn covers(layer: &Shown) -> bool {
    let is_solid = layer.opacity >= OPAQUE && !layer.is_text();
    is_solid && (layer.is_plate || opaque_paint(&layer.node).is_some())
}

/// The colour of a ground, `None` for a plate, a picture or a gradient.
fn ground_color(layer: &Shown) -> Option<[f32; 3]> {
    if layer.is_plate {
        return None;
    }
    opaque_paint(&layer.node).and_then(rgb)
}

/// The uppermost fill that nothing shows through.
fn opaque_paint(node: &RawNode) -> Option<&RawFill> {
    let fills = node.fills.iter().flatten();
    fills
        .filter(|fill| fill.visible)
        .rfind(|fill| alpha(fill) >= OPAQUE)
}

/// Of the most see-through part of a paint. A picture counts as opaque.
fn alpha(fill: &RawFill) -> f32 {
    let color = fill.solid().map_or(fill.opacity, |[.., alpha]| alpha);
    let stops = fill.stops.iter().map(|stop| stop.color.a * fill.opacity);
    stops.fold(color, f32::min)
}

fn top_color(layer: &Shown) -> Option<[f32; 3]> {
    let mut fills = layer.node.fills.iter().flatten();
    fills.rfind(|fill| fill.visible).and_then(rgb)
}

fn rgb(fill: &RawFill) -> Option<[f32; 3]> {
    fill.solid().map(|[r, g, b, _]| [r, g, b])
}

/// Colours that are the same in the design differ in their last bits: their hex does not.
fn hex([r, g, b]: [f32; 3]) -> String {
    srgb_to_hex([r, g, b, 1.0])[..7].to_string()
}
