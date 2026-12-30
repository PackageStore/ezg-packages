//! The parts of a button in all its states.

use std::collections::HashMap;

use figcraft_bevy_schema::variant_props;

use super::Report;
use super::tree::{Screen, Shown};
use crate::shapes::has_prefix;

pub const DEFAULT_BUTTON_PREFIX: &str = "Btn-";
pub const DEFAULT_PART_TOLERANCE: f64 = 2.0;
pub const DEFAULT_PRESSED_STATE: &str = "Pressed";
pub const DEFAULT_PRESSED_DIP: f64 = 6.0;
/// The property of a variant that names its state.
const STATE: &str = "State";
/// Pictures that differ less in size, in design pixels, are as large as each other.
const SAME_SIZE: f64 = 0.5;

pub struct ButtonOptions {
    /// Component sets whose name starts with one of these are buttons.
    pub button_prefixes: Vec<String>,
    /// How far a part may stand from its place, in design pixels.
    pub tolerance: f64,
    pub pressed_state: String,
    /// How much lower the pressed button stands: its body, or each part that stands on the button itself.
    pub pressed_dip: f64,
    /// Parts whose place is the state, as a set and the name of the part.
    pub allowed_moves: Vec<(String, String)>,
    /// Components whose name starts with one of these are pictures: nothing in them is checked, and one may take the
    /// place of another or have another size.
    pub picture_prefixes: Vec<String>,
}

impl Default for ButtonOptions {
    fn default() -> Self {
        Self {
            button_prefixes: vec![DEFAULT_BUTTON_PREFIX.into()],
            tolerance: DEFAULT_PART_TOLERANCE,
            pressed_state: DEFAULT_PRESSED_STATE.into(),
            pressed_dip: DEFAULT_PRESSED_DIP,
            allowed_moves: Vec::new(),
            picture_prefixes: Vec::new(),
        }
    }
}

/// Where a part is found again in another state: the names on the way to it, and which one of that name it is.
type Place<'a> = (Vec<&'a str>, usize);

#[derive(Clone, Copy)]
struct Part<'a> {
    index: usize,
    layer: &'a Shown,
    /// Name of the variant it is in.
    variant: &'a str,
    /// Its middle, from the middle of the layer it is in: a group that moves is one fault, not one for each part.
    offset: [f64; 2],
    /// How much of its offset is the button going down.
    dip: f64,
}

pub fn button_parts(screen: &Screen, options: &ButtonOptions, report: &mut Report) {
    for (index, layer) in screen.layers.iter().enumerate() {
        let is_set = layer.node.type_name() == "componentSet";
        if is_set && has_prefix(&layer.kind, &options.button_prefixes) {
            check_set(screen, index, options, report);
        }
    }
}

/// Holds every part against the first variant that has it, among those that differ in their state only.
fn check_set(screen: &Screen, set: usize, options: &ButtonOptions, report: &mut Report) {
    let set_name = &screen.layers[set].kind;
    let mut firsts = HashMap::new();
    for variant in screen.children(set) {
        let mut props = variant_props(screen.layers[variant].node.name());
        let state = props.remove(STATE);
        let is_pressed = state.is_some_and(|state| state == options.pressed_state);
        let dip = if is_pressed { options.pressed_dip } else { 0.0 };
        for (place, part) in parts(screen, variant, dip, &options.picture_prefixes) {
            let first = *firsts.entry((props.clone(), place)).or_insert(part);
            if first.index == part.index || options.allows(set_name, part.layer.node.name()) {
                continue;
            }
            report.seen += 1;
            let [dx, dy] = options.shift(&first, &part);
            if dx.abs().max(dy.abs()) > options.tolerance {
                let (name, before) = (part.layer.node.name(), first.variant);
                let says = format!(
                    "{name} of {set_name} stands {dx:+.1}, {dy:+.1} px from its place in {before}"
                );
                report.add(screen, part.index, says);
            }
        }
    }
}

/// The parts of a variant, without those inside a picture.
fn parts<'a>(
    screen: &'a Screen,
    variant: usize,
    dip: f64,
    picture_prefixes: &[String],
) -> Vec<(Place<'a>, Part<'a>)> {
    let layers = &screen.layers;
    let mut counts: HashMap<Vec<&str>, usize> = HashMap::new();
    let mut parts = Vec::new();
    for index in screen.below(variant) {
        let around: Vec<_> = screen
            .above(index)
            .take_while(|it| *it != variant)
            .collect();
        let is_in_picture = around
            .iter()
            .any(|it| has_prefix(&layers[*it].kind, picture_prefixes));
        if is_in_picture {
            continue;
        }
        let holder = around.first().copied().unwrap_or(variant);
        let way = [index].into_iter().chain(around);
        let names: Vec<_> = way.map(|it| layers[it].node.name()).collect();
        let count = counts.entry(names.clone()).or_default();
        *count += 1;
        let ([x, y], [left, top]) = (
            layers[index].bounds.center(),
            layers[holder].bounds.center(),
        );
        let part = Part {
            index,
            layer: &layers[index],
            variant: layers[variant].node.name(),
            offset: [x - left, y - top],
            dip: if holder == variant { dip } else { 0.0 },
        };
        parts.push(((names, *count), part));
    }
    parts
}

impl ButtonOptions {
    fn allows(&self, set: &str, part: &str) -> bool {
        let mut moves = self.allowed_moves.iter();
        moves.any(|(of, name)| of == set && name == part)
    }

    /// How far a part stands from its place in the first state that has it.
    fn shift(&self, first: &Part, part: &Part) -> [f64; 2] {
        if self.is_other_picture(first.layer, part.layer) {
            return [0.0; 2];
        }
        let [mut dx, mut dy] = [0, 1].map(|axis| part.offset[axis] - first.offset[axis]);
        if part.layer.node.characters != first.layer.node.characters {
            // Other words may stand without the icon beside them, but on the same line.
            dx = 0.0;
        }
        let without_dip = dy - (part.dip - first.dip);
        if without_dip.abs() < dy.abs() {
            dy = without_dip;
        }
        [dx, dy]
    }

    fn is_other_picture(&self, one: &Shown, other: &Shown) -> bool {
        let is_picture = |layer: &Shown| has_prefix(&layer.kind, &self.picture_prefixes);
        if !is_picture(one) && !is_picture(other) {
            return false;
        }
        let (width, height) = (
            one.bounds.width() - other.bounds.width(),
            one.bounds.height() - other.bounds.height(),
        );
        one.kind != other.kind || width.abs().max(height.abs()) > SAME_SIZE
    }
}
