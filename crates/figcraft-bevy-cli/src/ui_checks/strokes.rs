//! Boxes without an outline, for a style whose shapes come from light and shadow alone.

use super::Report;
use super::tree::{Screen, Shown};
use crate::convert::BOXES;
use crate::raw::RawFill;
use crate::shapes::has_prefix;

/// Every box is looked at, but for those of a picture: components whose name starts with one of `pictures`.
pub fn no_box_stroke(screen: &Screen, pictures: &[String], report: &mut Report) {
    let is_picture = |index: usize| has_prefix(&screen.layers[index].kind, pictures);
    for (index, layer) in screen.layers.iter().enumerate() {
        let is_box = BOXES.contains(&layer.node.type_name());
        if !is_box || layer.opacity <= 0.0 {
            continue;
        }
        if is_picture(index) || screen.above(index).any(is_picture) {
            continue;
        }
        report.seen += 1;
        if let Some(weight) = outline(layer) {
            let says = format!("{} has a stroke of {weight} px", layer.node.name());
            report.add(screen, index, says);
        }
    }
}

/// Width of the stroke that shows.
fn outline(layer: &Shown) -> Option<f64> {
    let is_seen = |paint: &RawFill| paint.visible && paint.opacity > 0.0;
    let mut paints = layer.node.strokes.iter().flatten();
    let weight = layer.node.stroke.as_ref()?.weight;
    (weight > 0.0 && paints.any(is_seen)).then_some(weight)
}
