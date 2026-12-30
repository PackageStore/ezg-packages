//! The size of the portraits on cards.

use super::Report;
use super::tree::Screen;
use crate::shapes::has_prefix;

pub const DEFAULT_PORTRAIT_PREFIX: &str = "Portrait-";
pub const DEFAULT_CARD_PREFIX: &str = "Card-";
/// Sizes that differ less, in design pixels, are the same.
const SAME_SIZE: f64 = 0.5;

pub struct PortraitOptions {
    /// Components whose name starts with one of these are portraits.
    pub portrait_prefixes: Vec<String>,
    /// Components whose name starts with one of these are cards.
    pub card_prefixes: Vec<String>,
}

impl Default for PortraitOptions {
    fn default() -> Self {
        Self {
            portrait_prefixes: vec![DEFAULT_PORTRAIT_PREFIX.into()],
            card_prefixes: vec![DEFAULT_CARD_PREFIX.into()],
        }
    }
}

/// Another portrait or state sets an instance back to the size of its main component, and the window of the card hides
/// what is too large.
pub fn portrait_size(screen: &Screen, options: &PortraitOptions, report: &mut Report) {
    for (index, portrait) in screen.layers.iter().enumerate() {
        let Some([width, height]) = portrait.main_size else {
            continue;
        };
        if !has_prefix(&portrait.kind, &options.portrait_prefixes) {
            continue;
        }
        let mut above = screen.above(index).map(|it| &screen.layers[it].kind);
        let Some(card) = above.find(|kind| has_prefix(kind, &options.card_prefixes)) else {
            continue;
        };
        report.seen += 1;
        let own = &portrait.bounds;
        let miss = (own.width() - width)
            .abs()
            .max((own.height() - height).abs());
        if miss < SAME_SIZE {
            let kind = &portrait.kind;
            let says =
                format!("{kind} in {card} has the size of its main component, {width} × {height}");
            report.add(screen, index, says);
        }
    }
}
