//! What a drawing of the design leaves out.

use serde_json::{Value, json};

use crate::raw::NodeId;
use crate::resolve::Layer;

#[derive(Default)]
pub struct Unshown {
    /// Layers with all that is in them.
    hidden: Vec<NodeId>,
    /// Layers whose own fills, strokes and effects are left out.
    bare: Vec<NodeId>,
    /// As `bare`, but their strokes keep the room they take in an auto layout.
    unstroked: Vec<NodeId>,
    /// Layers with all that is in them. They keep their room too.
    clear: Vec<NodeId>,
}

impl Unshown {
    /// What the game does not show of a layer.
    pub fn of(root: &Layer, is_root_bare: bool) -> Self {
        let mut unshown = Self::default();
        unshown.add(root, is_root_bare);
        unshown
    }

    fn add(&mut self, layer: &Layer, is_bare: bool) {
        let bind = layer.node.bind().unwrap_or_default();
        if bind.is_placeholder_skipped() || bind.rect_only {
            self.hidden.push(layer.node.id);
            return;
        }
        // The game keeps the words of a text without paint.
        let is_bare = (is_bare || bind.no_paint) && layer.node.type_name() != "text";
        if is_bare {
            self.bare.push(layer.node.id);
        }
        if is_bare && layer.is_plate() {
            let slices = layer.children.iter().map(|slice| slice.node.id);
            self.hidden.extend(slices);
            return;
        }
        for child in &layer.children {
            self.add(child, false);
        }
    }

    /// Leaves out all of `layer` but `part` too, and moves nothing: an auto layout closes the gap of a hidden layer.
    pub fn leave_only(&mut self, part: NodeId, layer: &Layer) {
        if layer.node.id == part {
            return;
        }
        let has_strokes = layer.node.strokes.as_ref().is_some_and(|it| !it.is_empty());
        let bare = if has_strokes {
            &mut self.unstroked
        } else {
            &mut self.bare
        };
        bare.push(layer.node.id);
        for child in &layer.children {
            if holds(child, part) {
                self.leave_only(part, child);
            } else if child.node.is_mask != Some(true) {
                // A clear mask would clear what it cuts.
                self.clear.push(child.node.id);
            }
        }
    }

    /// The commands that take it out of the design.
    pub fn steps(&self) -> Vec<Value> {
        let unseen = json!({"type": "solid", "color": "#000000", "visible": false});
        let steps = [
            (
                "object.toggleVisible",
                &self.hidden,
                json!({"visible": false}),
            ),
            (
                "node.set",
                &self.bare,
                json!({"fills": [], "strokes": [], "effects": []}),
            ),
            (
                "node.set",
                &self.unstroked,
                json!({"fills": [], "strokes": [unseen], "effects": []}),
            ),
            ("node.set", &self.clear, json!({"opacity": 0})),
        ];
        let steps = steps.into_iter().filter(|(_, ids, _)| !ids.is_empty());
        steps
            .map(|(command, ids, mut params)| {
                params["ids"] = json!(ids);
                json!({"command": command, "params": params})
            })
            .collect()
    }
}

fn holds(layer: &Layer, part: NodeId) -> bool {
    layer.node.id == part || layer.children.iter().any(|child| holds(child, part))
}
