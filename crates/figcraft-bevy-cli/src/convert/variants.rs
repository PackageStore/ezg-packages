//! Component sets and instances of their variants: hosts that show one variant and hold the others or point to them.

use std::mem;

use anyhow::Result;
use figcraft_bevy_schema::{
    Constraints, LayoutSpec, Rect, UiNode, UiNodeKind, UiTree, UiTreeKind, UiVariant, variant_props,
};

use super::layout::{Parent, transform_of};
use super::{Converter, tree_of};
use crate::raw::{NodeId, RawDocument, RawNode};
use crate::resolve::Layer;

/// Sizes that differ less, in design units, are the same.
const SAME_SIZE: f64 = 0.01;

impl RawDocument {
    /// The component a layer is, or the one an instance shows.
    pub(crate) fn component_of(&self, node: &RawNode) -> Option<&RawNode> {
        let id = match node.type_name() {
            "component" => node.id,
            _ => node.kind.as_ref()?.component?,
        };
        self.nodes.get(&id)
    }

    /// The set `component` is a variant of.
    pub fn set_of(&self, component: &RawNode) -> Option<&RawNode> {
        let parent = self.nodes.get(&component.parent?)?;
        (parent.type_name() == "componentSet").then_some(parent)
    }

    /// The variant `instance` shows, and its set.
    pub(crate) fn variant_of(&self, instance: &RawNode) -> Option<(&RawNode, &RawNode)> {
        if instance.type_name() != "instance" {
            return None;
        }
        let variant = self.component_of(instance)?;
        Some((variant, self.set_of(variant)?))
    }
}

impl Converter<'_> {
    /// The host of a set is as large as its first variant. Its place on the sheet of the set means nothing.
    pub(super) fn set(&mut self, layer: &Layer) -> Result<UiTree> {
        let mut variants = Vec::new();
        for variant in &layer.children {
            let Some(root) = self.node(variant, Parent::Game)? else {
                continue;
            };
            variants.push(UiVariant {
                id: root.id.clone(),
                name: root.name.clone(),
                props: variant_props(&root.name),
                root,
            });
        }
        let first = variants.first();
        let size = first.map_or(Rect::default(), |variant| variant.root.layout.rect());
        let mut host = UiNode::new(
            layer.node.id.to_string(),
            layer.node.name(),
            UiNodeKind::ComponentVariantHost,
            LayoutSpec::absolute(size, Constraints::default()),
        );
        host.bind = layer.node.bind();
        Ok(tree_of(
            layer,
            UiTreeKind::ComponentSet,
            size,
            host,
            variants,
        ))
    }

    /// An instance of a variant as the host of its whole set: the variant as the design shows it, then the file of the
    /// set or, without one, the other variants, hidden, as their set draws them. `None` for any other layer.
    pub(super) fn host(&mut self, layer: &Layer, parent: Parent) -> Result<Option<UiNode>> {
        let document = &self.archive.document;
        let is_rect_only = layer.node.bind().is_some_and(|bind| bind.rect_only);
        if self.is_in_hidden || is_rect_only {
            return Ok(None);
        }
        let Some((variant, set)) = document.variant_of(&layer.node) else {
            return Ok(None);
        };
        let mut shown = self.plain(layer, Parent::Game)?;
        let mut host = UiNode::new(
            mem::replace(&mut shown.id, variant.id.to_string()),
            mem::replace(&mut shown.name, variant.name().to_string()),
            UiNodeKind::ComponentVariantHost,
            self.layout(&layer.node, parent)?,
        );
        host.resized = resized(&layer.node, variant);
        host.transform = transform_of(&layer.node, parent);
        host.visible = mem::replace(&mut shown.visible, true);
        host.bind = shown.bind.take();
        host.children.push(shown);
        host.component_set_path = self.set_files.get(&set.id).cloned();
        if host.component_set_path.is_some() {
            return Ok(Some(host));
        }
        for other in set.children.iter().filter(|id| **id != variant.id) {
            host.children.extend(self.hidden(*other)?);
        }
        Ok(Some(host))
    }

    /// Instances in it stay what they show: a host for each of them, in every hidden variant, would multiply the layers.
    fn hidden(&mut self, variant: NodeId) -> Result<Option<UiNode>> {
        if let Some(known) = self.hidden.get(&variant) {
            return Ok(known.clone());
        }
        let layer = self.archive.document.layer_tree(variant)?;
        self.is_in_hidden = true;
        let node = self.node(&layer, Parent::Game);
        self.is_in_hidden = false;
        let mut node = node?;
        if let Some(node) = &mut node {
            node.visible = false;
            node.bind = None;
        }
        self.hidden.insert(variant, node.clone());
        Ok(node)
    }
}

/// Whether `instance` is drawn in a width and a height of its own. One that hugs its content owes its size to that.
fn resized(instance: &RawNode, variant: &RawNode) -> [bool; 2] {
    let child = instance.child_layout.clone().unwrap_or_default();
    let ([width, height], [own_width, own_height]) = (instance.size(), variant.size());
    [
        child.sizing_h != "hug" && (width - own_width).abs() > SAME_SIZE,
        child.sizing_v != "hug" && (height - own_height).abs() > SAME_SIZE,
    ]
}
