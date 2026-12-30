//! Layers written one inside the other, laid out as a document keeps them.

use std::collections::HashMap;

use figcraft_bevy_cli::raw::RawDocument;
use figcraft_bevy_cli::ui_checks::{Options, Report, check};
use serde_json::{Value, json};

use crate::common::{layer, open};

/// Of every main component that is only named.
const MAIN: [f64; 4] = [0.0, 0.0, 236.0, 296.0];

pub fn node(kind: &str, name: &str, place: [f64; 4], more: Value, inside: Vec<Value>) -> Value {
    let mut node = layer(0, kind, name, place, more);
    node["inside"] = json!(inside);
    node
}

pub fn frame(name: &str, more: Value, inside: Vec<Value>) -> Value {
    node("frame", name, [0.0, 0.0, 400.0, 400.0], more, inside)
}

pub fn words(says: &str, size: f64, more: Value) -> Value {
    words_at([0.0, 0.0, 100.0, 40.0], says, size, more)
}

pub fn words_at(place: [f64; 4], says: &str, size: f64, more: Value) -> Value {
    let mut text = node("text", "Label", place, more, vec![]);
    text["characters"] = json!(says);
    text["style"] = json!({"font_size": size});
    text
}

/// An instance of `Card` or, for a variant, of `Card/State=Ready`.
pub fn copy(main: &str, place: [f64; 4], inside: Vec<Value>) -> Value {
    node("instance", "Copy", place, json!({"main": main}), inside)
}

pub fn paint([r, g, b]: [u8; 3]) -> Value {
    let [r, g, b] = [r, g, b].map(|channel| f32::from(channel) / 255.0);
    json!([{"type": "solid", "color": {"r": r, "g": g, "b": b, "a": 1.0}}])
}

#[derive(Default)]
struct Layers {
    all: Vec<Value>,
    mains: HashMap<String, u64>,
}

impl Layers {
    fn add(&mut self, mut node: Value, parent: Option<u64>) -> u64 {
        let id = self.all.len() as u64 + 2;
        self.all.push(Value::Null);
        let fields = node.as_object_mut().unwrap();
        let inside = fields.remove("inside").unwrap();
        let main = fields.remove("main");
        let inside = inside.as_array().unwrap().iter();
        let children: Vec<_> = inside.map(|it| self.add(it.clone(), Some(id))).collect();
        node["id"] = json!(id);
        node["children"] = json!(children);
        if let Some(parent) = parent {
            node["parent"] = json!(parent);
        }
        if let Some(main) = main {
            let main = self.main(main.as_str().unwrap());
            node["kind"] = json!({"type": "instance", "component": main});
        }
        self.all[id as usize - 2] = node;
        id
    }

    fn main(&mut self, name: &str) -> u64 {
        if let Some(known) = self.mains.get(name) {
            return *known;
        }
        let component = |name| node("component", name, MAIN, json!({}), vec![]);
        let id = match name.split_once('/') {
            Some((set, variant)) => {
                let inside = vec![component(variant)];
                let set = node("componentSet", set, MAIN, json!({}), inside);
                self.add(set, None) + 1
            }
            None => self.add(component(name), None),
        };
        self.mains.insert(name.to_string(), id);
        id
    }
}

/// These layers on one page, with the main components they name.
pub fn layers_of(roots: Vec<Value>) -> Vec<Value> {
    let mut layers = Layers::default();
    for root in roots {
        layers.add(root, None);
    }
    layers.all
}

pub fn laid_out(roots: Vec<Value>) -> RawDocument {
    open(layers_of(roots), &[]).document
}

/// What the only check of the options says.
pub fn report(roots: Vec<Value>, options: &Options) -> Report {
    let mut reports = check(&laid_out(roots), options).unwrap();
    assert_eq!(reports.len(), 1);
    reports.remove(0)
}
