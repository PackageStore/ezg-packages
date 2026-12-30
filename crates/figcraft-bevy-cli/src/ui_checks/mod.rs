//! UI gate: texts large enough and legible on what they stand on, buttons whose parts keep their place in every
//! state, portraits fitted to their card.
//!
//! A check that finds nothing to look at fails: after a component is renamed it would pass without having looked.

use std::collections::HashSet;
use std::fmt;

use anyhow::{Result, bail, ensure};
use clap::ValueEnum;

mod buttons;
mod portraits;
mod strokes;
mod text;
mod tree;

pub use buttons::{
    ButtonOptions, DEFAULT_BUTTON_PREFIX, DEFAULT_PART_TOLERANCE, DEFAULT_PRESSED_DIP,
    DEFAULT_PRESSED_STATE,
};
pub use portraits::{DEFAULT_CARD_PREFIX, DEFAULT_PORTRAIT_PREFIX, PortraitOptions};
pub use text::{DEFAULT_CONTRAST, PlateOptions, TextColor, TextContrast};

use crate::archive::RootLayer;
use crate::raw::{NodeId, RawDocument};
use crate::shapes::has_prefix;
use text::PlateRules;
use tree::Screen;

pub const DEFAULT_MIN_FONT_SIZE: f32 = 28.0;

#[derive(Debug, Clone, Copy, PartialEq, Eq, ValueEnum)]
pub enum Check {
    /// No text is smaller than --min-font-size
    FontSize,
    /// The parts of a button keep their place in all its states
    ButtonParts,
    /// No portrait on a card is left in the size of its main component
    PortraitSize,
    /// Texts of a colour stand on a ground they contrast with, and no layer on a ground it may not be on
    TextOnPlate,
    /// No box has a stroke, for a style without outlines
    NoBoxStroke,
}

impl fmt::Display for Check {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        let value = self.to_possible_value().expect("no check is hidden");
        f.write_str(value.get_name())
    }
}

pub struct Options {
    pub checks: Vec<Check>,
    /// Only the pages of these names. Every page when empty.
    pub pages: Vec<String>,
    /// Only the root layers of this name.
    pub screen: Option<String>,
    /// Root layers whose name starts with one of these are for the makers, not for the player.
    pub skip_root_prefixes: Vec<String>,
    pub min_font_size: f32,
    pub buttons: ButtonOptions,
    pub portraits: PortraitOptions,
    pub plates: PlateOptions,
}

impl Default for Options {
    fn default() -> Self {
        Self {
            checks: vec![Check::FontSize, Check::ButtonParts, Check::PortraitSize],
            pages: Vec::new(),
            screen: None,
            skip_root_prefixes: Vec::new(),
            min_font_size: DEFAULT_MIN_FONT_SIZE,
            buttons: ButtonOptions::default(),
            portraits: PortraitOptions::default(),
            plates: PlateOptions::default(),
        }
    }
}

#[derive(Debug, Clone, PartialEq)]
pub struct Fault {
    /// The same for every copy of a fault.
    pub says: String,
    pub screen: String,
    pub path: String,
    pub id: NodeId,
}

#[derive(Debug)]
pub struct Report {
    pub check: Check,
    /// How many layers the check looked at.
    pub seen: usize,
    pub faults: Vec<Fault>,
}

pub fn check(document: &RawDocument, options: &Options) -> Result<Vec<Report>> {
    let rules = PlateRules::new(document, options)?;
    let mut reports: Vec<Report> = options.checks.iter().copied().map(Report::new).collect();
    for root in roots(document, options)? {
        let screen = Screen::read(document, root.id)?;
        for report in &mut reports {
            match report.check {
                Check::FontSize => text::font_size(&screen, options.min_font_size, report),
                Check::ButtonParts => buttons::button_parts(&screen, &options.buttons, report),
                Check::PortraitSize => {
                    portraits::portrait_size(&screen, &options.portraits, report);
                }
                Check::TextOnPlate => text::text_on_plate(&screen, &rules, report),
                Check::NoBoxStroke => {
                    strokes::no_box_stroke(&screen, &options.buttons.picture_prefixes, report);
                }
            }
        }
    }
    Ok(reports)
}

/// The root layers to check. A page or a screen that is not there is an error, or the rest would pass without it.
fn roots(document: &RawDocument, options: &Options) -> Result<Vec<RootLayer>> {
    for wanted in &options.pages {
        let mut pages = document
            .pages
            .iter()
            .filter_map(|id| document.nodes.get(id));
        if !pages.any(|page| page.name() == wanted) {
            bail!("the design has no page {wanted:?}");
        }
    }
    let mut roots = document.roots()?;
    roots.retain(|root| {
        let is_on_page = options.pages.is_empty() || options.pages.contains(&root.page);
        let is_asked = options.screen.as_ref().is_none_or(|it| *it == root.name);
        is_on_page && is_asked && !has_prefix(&root.name, &options.skip_root_prefixes)
    });
    ensure!(
        !roots.is_empty(),
        "no screen or component to check: is the name right?"
    );
    Ok(roots)
}

impl Report {
    fn new(check: Check) -> Self {
        Self {
            check,
            seen: 0,
            faults: Vec::new(),
        }
    }

    pub fn passes(&self) -> bool {
        self.seen > 0 && self.faults.is_empty()
    }

    fn add(&mut self, screen: &Screen, index: usize, says: String) {
        self.faults.push(Fault {
            says,
            screen: screen.layers[0].node.name().to_string(),
            path: screen.path(index),
            id: screen.layers[index].node.id,
        });
    }

    /// The faults that say the same together, in the order they were found.
    fn alike(&self) -> Vec<Vec<&Fault>> {
        let mut groups: Vec<Vec<&Fault>> = Vec::new();
        for fault in &self.faults {
            match groups.iter_mut().find(|group| group[0].says == fault.says) {
                Some(group) => group.push(fault),
                None => groups.push(vec![fault]),
            }
        }
        groups
    }
}

/// Every fault once, with the number of its copies and the first of them on each screen.
impl fmt::Display for Report {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        let Self {
            check,
            seen,
            faults,
        } = self;
        for copies in self.alike() {
            writeln!(f, "FAIL {check}: {} (x{})", copies[0].says, copies.len())?;
            let mut screens = HashSet::new();
            for fault in copies.iter().filter(|it| screens.insert(&it.screen)) {
                writeln!(f, "       {} ({})", fault.path, fault.id)?;
            }
        }
        if *seen == 0 {
            writeln!(
                f,
                "FAIL {check}: it found nothing to look at, so it says nothing. Has a component a new name?"
            )?;
        }
        write!(f, "{check}: {seen} looked at, {} violations", faults.len())
    }
}
