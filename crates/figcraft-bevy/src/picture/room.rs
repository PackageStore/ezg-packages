//! The box for a picture of the game that stands whole in a node.

use std::ptr;

use bevy::prelude::*;
use figcraft_bevy_schema::{CrossAlign, LayoutSpec, MainAlign, UiNode};

/// A node and the box in its middle for a picture that stands whole, as the design file draws them.
#[derive(Debug, Clone, Copy, PartialEq)]
pub(crate) struct Room {
    node: Vec2,
    picture: Vec2,
}

impl Room {
    pub fn of(spec: &UiNode) -> Self {
        let node = size_of(spec);
        Self {
            node,
            picture: node,
        }
    }

    /// A picture alone in the middle of a frame has the shape of its sample, so the box takes the
    /// shape of the frame. It is as large as the sample needs: a small icon on a wide button stays
    /// small.
    pub fn within(parent: &UiNode, spec: &UiNode) -> Self {
        let Self { node, .. } = Self::of(spec);
        let slot = slot_for(parent, spec).filter(|slot| slot.min_element() > 0.0);
        let picture = slot.map_or(node, |slot| slot * (node / slot).max_element());
        Self { node, picture }
    }

    /// `filling`, a node as large as this one, as large as `texture` in the box and around the same
    /// middle. Its edges are not under a stroke, so it has no border that hides them there.
    pub fn hold(&self, texture: Vec2, filling: &Node) -> Node {
        let size = texture * (self.picture / texture).min_element();
        let edge = (self.node - size) * 0.5;
        let margin = |margin: Val, edge: f32| match margin {
            Val::Px(margin) => px(margin + edge),
            _ => px(edge),
        };
        Node {
            width: px(size.x),
            height: px(size.y),
            min_width: auto(),
            min_height: auto(),
            max_width: auto(),
            max_height: auto(),
            flex_grow: 0.0,
            flex_shrink: 0.0,
            flex_basis: auto(),
            border: UiRect::ZERO,
            margin: UiRect {
                left: margin(filling.margin.left, edge.x),
                right: margin(filling.margin.right, edge.x),
                top: margin(filling.margin.top, edge.y),
                bottom: margin(filling.margin.bottom, edge.y),
            },
            ..filling.clone()
        }
    }
}

fn size_of(spec: &UiNode) -> Vec2 {
    let rect = spec.layout.rect();
    Vec2::new(rect.width, rect.height)
}

/// The inside of `parent` when all it does is to centre `spec`.
fn slot_for(parent: &UiNode, spec: &UiNode) -> Option<Vec2> {
    let LayoutSpec::Flex {
        main_align: MainAlign::Center,
        cross_align: CrossAlign::Center,
        padding,
        ..
    } = parent.layout
    else {
        return None;
    };
    let flows = |node: &UiNode| node.layout.pin().is_none();
    let mut others = parent.children.iter().filter(|it| !ptr::eq(*it, spec));
    let is_alone = flows(spec) && !others.any(|it| it.visible && flows(it));
    let around = Vec2::new(padding.left + padding.right, padding.top + padding.bottom);
    is_alone.then(|| size_of(parent) - around)
}

/// Gives `node` the size and the border of `other` and leaves it all else, which the game may have
/// changed.
pub fn resize(mut node: Mut<Node>, other: &Node) {
    let new = Node {
        width: other.width,
        height: other.height,
        min_width: other.min_width,
        min_height: other.min_height,
        max_width: other.max_width,
        max_height: other.max_height,
        flex_grow: other.flex_grow,
        flex_shrink: other.flex_shrink,
        flex_basis: other.flex_basis,
        border: other.border,
        margin: other.margin,
        ..node.clone()
    };
    node.set_if_neq(new);
}
