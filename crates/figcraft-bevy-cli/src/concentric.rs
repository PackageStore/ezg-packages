//! Concentric corner gate: `R_outer = R_inner + padding` on every nested pair of rounded shapes.
//!
//! A corner nests when both gaps between the two shapes are smaller than the outer radius. With gaps of two sizes, any
//! inner radius between the two answers holds. Art (a 9-slice plate or a picture) has its corners in its pixels, and
//! a child follows the nearer of its silhouette and its painted window. A picture that is no plate follows nothing
//! itself: its outline is drawn, not set. A full circle and a plate with studs on its corners have no arc to compare:
//! they are counted as `skipped`.

use std::fmt;

use anyhow::Result;

use crate::archive::FigCraftArchive;
use crate::contour::Contour;
use crate::shapes::{Shape, ShapeReader};

pub const DEFAULT_TOLERANCE: f64 = 2.0;
/// How far a child may stand over the edge it follows: a rim drawn on the frame of a plate.
const OVERHANG: f64 = 3.0;
/// How far a child may stand out of the shape that holds it.
const LEAK: f64 = 1.0;

pub struct Options {
    /// Only the root layers of this name.
    pub screen: Option<String>,
    pub tolerance: f64,
    /// Layers are pictures when their name, or that of their component or of its set, starts with one of these: neither
    /// they nor anything in them is checked.
    pub picture_prefixes: Vec<String>,
}

impl Default for Options {
    fn default() -> Self {
        Self {
            screen: None,
            tolerance: DEFAULT_TOLERANCE,
            picture_prefixes: Vec::new(),
        }
    }
}

#[derive(Debug, Clone, PartialEq)]
pub struct Violation {
    pub screen: String,
    pub outer_path: String,
    pub inner_path: String,
    pub outer_radius: f64,
    pub inner_radius: f64,
    /// The gaps at the worst corner: horizontal, vertical.
    pub gap: [f64; 2],
    /// How much the inner radius is too large, or too small when negative.
    pub miss: f64,
}

impl fmt::Display for Violation {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        let Self {
            screen,
            outer_path,
            inner_path,
            outer_radius,
            inner_radius,
            gap: [dx, dy],
            miss,
        } = self;
        writeln!(
            f,
            "{screen}: outer {outer_radius:.1}, inner {inner_radius:.1}, gaps {dx:.1} and {dy:.1}, off {miss:+.1}"
        )?;
        write!(f, "    outer {outer_path}\n    inner {inner_path}")
    }
}

#[derive(Debug, Default)]
pub struct Report {
    pub screens: usize,
    pub pairs: usize,
    /// Pairs out of tolerance whose inner shape has no arc.
    pub skipped: usize,
    pub violations: Vec<Violation>,
}

struct Verdict {
    gap: [f64; 2],
    outer: f64,
    inner: f64,
    miss: f64,
}

pub fn check(archive: &FigCraftArchive, options: &Options) -> Result<Report> {
    let mut reader = ShapeReader::new(archive, &options.picture_prefixes);
    let mut report = Report::default();
    for root in archive.document.roots()? {
        let is_asked = options
            .screen
            .as_ref()
            .is_none_or(|screen| *screen == root.name);
        if is_asked && !reader.is_picture_name(&root.name) {
            let shapes = reader.shapes_of(&archive.document.layer_tree(root.id)?)?;
            report.screens += 1;
            report.add(&root.name, &shapes, options.tolerance);
        }
    }
    Ok(report)
}

impl Report {
    fn add(&mut self, screen: &str, shapes: &[Shape], tolerance: f64) {
        for (outer, inner) in pairs(shapes) {
            let Some(verdict) = judge(outer, inner) else {
                continue;
            };
            self.pairs += 1;
            if verdict.miss.abs() <= tolerance {
                continue;
            }
            if has_no_arc(inner) {
                self.skipped += 1;
                continue;
            }
            self.violations.push(Violation {
                screen: screen.to_string(),
                outer_path: outer.path.clone(),
                inner_path: inner.path.clone(),
                outer_radius: verdict.outer,
                inner_radius: verdict.inner,
                gap: verdict.gap,
                miss: verdict.miss,
            });
        }
    }
}

/// Each shape but the pictures with the smallest one below it that holds it.
fn pairs(shapes: &[Shape]) -> impl Iterator<Item = (&Shape, &Shape)> {
    let judged = shapes.iter().enumerate().filter(|(_, it)| !it.is_picture);
    judged.filter_map(|(index, inner)| {
        let holds = |outer: &&Shape| smallest(outer.bounds.gaps_to(&inner.bounds)) >= -LEAK;
        let below = shapes[..index].iter().rev().filter(holds);
        Some((
            below.min_by(|a, b| a.bounds.area().total_cmp(&b.bounds.area()))?,
            inner,
        ))
    })
}

fn smallest(gaps: [f64; 4]) -> f64 {
    gaps.into_iter().fold(f64::INFINITY, f64::min)
}

/// The worst nested corner of a pair, `None` when no corner nests.
fn judge(outer: &Shape, inner: &Shape) -> Option<Verdict> {
    let square = Contour {
        bounds: inner.bounds,
        radii: [0.0; 4],
    };
    let child = inner.contours.first().unwrap_or(&square);
    let distance = |edge: &Contour| smallest(edge.bounds.gaps_to(&child.bounds).map(f64::abs));
    let near = outer
        .contours
        .iter()
        .filter(|edge| smallest(edge.bounds.gaps_to(&child.bounds)) >= -OVERHANG);
    let edge = near.min_by(|a, b| distance(a).total_cmp(&distance(b)))?;
    let [left, top, right, bottom] = edge.bounds.gaps_to(&child.bounds);
    let corners = [[left, top], [right, top], [right, bottom], [left, bottom]];
    let verdicts = corners
        .into_iter()
        .zip(edge.radii)
        .zip(child.radii)
        .zip(largest_radii(child))
        .filter_map(|(((gap, big), small), limit)| {
            let (narrow, wide) = (gap[0].min(gap[1]), gap[0].max(gap[1]));
            let (low, high) = ((big - wide).min(limit), (big - narrow).min(limit));
            let miss = if small > high {
                small - high
            } else {
                (small - low).min(0.0)
            };
            (wide < big).then_some(Verdict {
                gap,
                outer: big,
                inner: small,
                miss,
            })
        });
    verdicts.reduce(|worst, next| {
        if next.miss.abs() > worst.miss.abs() {
            next
        } else {
            worst
        }
    })
}

/// Two round corners share the side between them, one alone may take all of it.
fn largest_radii(edge: &Contour) -> [f64; 4] {
    let (width, height) = (edge.bounds.width(), edge.bounds.height());
    let [tl, tr, br, bl] = edge.radii;
    let beside = [(tr, bl), (tl, br), (bl, tr), (br, tl)];
    let room = |side: f64, other: f64| if other > 0.0 { side / 2.0 } else { side };
    beside.map(|(across, along)| room(width, across).min(room(height, along)))
}

/// A plate with studs, or a full circle.
fn has_no_arc(shape: &Shape) -> bool {
    let Some(contour) = shape.contours.first() else {
        return true;
    };
    let (width, height) = (contour.bounds.width(), contour.bounds.height());
    (width - height).abs() < 1.5 && contour.radii[0] > 0.47 * width
}
