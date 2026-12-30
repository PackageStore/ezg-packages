//! The layers of a design as the player meets them: what shows, where, and of which component it is.

use anyhow::Result;

use crate::geometry::Bounds;
use crate::raw::{NodeId, RawDocument, RawNode};
use crate::resolve::Layer;

pub struct Shown {
    pub node: RawNode,
    /// The component it is or shows, for a variant the set; for any other layer its own name.
    pub kind: String,
    /// The size of the main component of an instance.
    pub main_size: Option<[f64; 2]>,
    /// The whole layer, with what is cut off.
    pub bounds: Bounds,
    /// What the frames that clip leave of it.
    pub visible: Bounds,
    /// With that of the layers it is in.
    pub opacity: f32,
    pub is_plate: bool,
    parent: Option<usize>,
    depth: usize,
}

/// All that shows of a root layer in paint order, itself first. What does not show is left out, and so are the slices
/// of a plate.
pub struct Screen {
    pub layers: Vec<Shown>,
}

impl Screen {
    pub fn read(document: &RawDocument, root: NodeId) -> Result<Self> {
        let mut screen = Self { layers: Vec::new() };
        let root = document.layer_tree(root)?;
        screen.add(document, root, None, &Bounds::EVERYWHERE);
        Ok(screen)
    }

    fn add(&mut self, document: &RawDocument, layer: Layer, parent: Option<usize>, frame: &Bounds) {
        let visible = layer.bounds.cut_to(frame);
        if !layer.node.is_visible() || visible.short_side() <= 0.0 {
            return;
        }
        let component = document.component_of(&layer.node);
        let family = component.map(|it| document.set_of(it).unwrap_or(it));
        let (above, depth) = parent.map_or((1.0, 0), |parent| {
            (self.layers[parent].opacity, self.layers[parent].depth + 1)
        });
        let index = self.layers.len();
        let is_plate = layer.is_plate();
        let frame = if layer.node.clip == Some(true) {
            visible
        } else {
            *frame
        };
        self.layers.push(Shown {
            kind: family.unwrap_or(&layer.node).name().to_string(),
            main_size: component.map(RawNode::size),
            bounds: layer.bounds,
            visible,
            opacity: above * layer.node.opacity.unwrap_or(1.0),
            is_plate,
            parent,
            depth,
            node: layer.node,
        });
        if is_plate {
            return;
        }
        for child in layer.children {
            self.add(document, child, Some(index), &frame);
        }
    }

    /// The layers a layer is in, the nearest first.
    pub fn above(&self, index: usize) -> impl Iterator<Item = usize> {
        std::iter::successors(self.layers[index].parent, |above| {
            self.layers[*above].parent
        })
    }

    /// All that shows in a layer, in paint order.
    pub fn below(&self, owner: usize) -> impl Iterator<Item = usize> {
        let depth = self.layers[owner].depth;
        (owner + 1..self.layers.len()).take_while(move |index| self.layers[*index].depth > depth)
    }

    pub fn children(&self, owner: usize) -> impl Iterator<Item = usize> {
        self.below(owner)
            .filter(move |index| self.layers[*index].parent == Some(owner))
    }

    pub fn path(&self, index: usize) -> String {
        let mut names: Vec<_> = [index].into_iter().chain(self.above(index)).collect();
        names.reverse();
        let names: Vec<_> = names
            .iter()
            .map(|it| self.layers[*it].node.name())
            .collect();
        names.join(" / ")
    }
}

impl Shown {
    pub fn is_text(&self) -> bool {
        self.node.type_name() == "text"
    }

    pub fn words(&self) -> &str {
        self.node.characters.as_deref().unwrap_or_default()
    }
}
