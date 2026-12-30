//! Which layer a key means: the one bound to it, or else the one of that name or path. A path,
//! `Bar-EnemyKeep/Value`, tells apart layers that share a name.

use std::ptr;

use crate::{Rect, UiNode, UiNodeKind, UiTree};

/// A layer that others stand in.
pub trait LayerAbove {
    fn name(&self) -> &str;
    /// Whether what stands right in it are variants.
    fn is_host(&self) -> bool;
    fn above(&self) -> Option<&Self>;
}

/// Whether `path` means a layer `name` in `above`: its name alone, or after as many of those above it
/// as the path has. A name may have a `/` of its own.
pub fn path_means<L: LayerAbove>(path: &str, name: &str, above: Option<&L>) -> bool {
    let Some(rest) = path.strip_suffix(name) else {
        return false;
    };
    let rest_above = rest.strip_suffix('/');
    rest.is_empty() || rest_above.is_some_and(|rest| ends_in(rest, above))
}

/// The path may leave out a variant: `Btn/Label` is the label in each variant of `Btn`.
fn ends_in<L: LayerAbove>(path: &str, layer: Option<&L>) -> bool {
    let Some(layer) = layer else {
        return false;
    };
    let above = layer.above();
    let is_variant = above.is_some_and(L::is_host);
    path_means(path, layer.name(), above) || (is_variant && ends_in(path, above))
}

impl UiNode {
    /// `plugin_data["bind"]`.
    pub fn bind_id(&self) -> Option<&str> {
        self.bind.as_ref()?.bind_id.as_deref()
    }

    pub fn is_host(&self) -> bool {
        self.node_kind == UiNodeKind::ComponentVariantHost
    }

    /// Whether neither it nor what is in it spawns.
    pub fn is_skipped(&self) -> bool {
        let bind = self.bind.as_ref();
        bind.is_some_and(|bind| bind.is_placeholder_skipped())
    }
}

struct Step<'a> {
    name: &'a str,
    is_host: bool,
    above: Option<&'a Step<'a>>,
}

impl LayerAbove for Step<'_> {
    fn name(&self) -> &str {
        self.name
    }

    fn is_host(&self) -> bool {
        self.is_host
    }

    fn above(&self) -> Option<&Self> {
        self.above
    }
}

impl UiTree {
    /// The layer bound to `key`, or else the first one of that name or path, bottom first, among those
    /// that spawn. The variants of a component set stand in its root.
    pub fn find(&self, key: &str) -> Option<&UiNode> {
        Some(self.locate(key)?.0)
    }

    /// Where the layer that `key` means as in [`UiTree::find`] stands in the design frame, or in its
    /// variant of a component set.
    pub fn area(&self, key: &str) -> Option<Rect> {
        Some(self.locate(key)?.1)
    }

    /// Names and areas of the layers right in the one that `key` means, bottom first: the cards of a row.
    /// Those of a host are its variants. None where there is no such layer.
    pub fn child_areas(&self, key: &str) -> Vec<(&str, Rect)> {
        let Some((layer, area)) = self.locate(key) else {
            return Vec::new();
        };
        let children = self.inside(layer);
        let areas = children.map(|child| (child.name.as_str(), area_in(child, area)));
        areas.collect()
    }

    fn locate(&self, key: &str) -> Option<(&UiNode, Rect)> {
        let is_bound = |layer: &UiNode, _: Option<&Step>| layer.bind_id() == Some(key);
        let is_named = |layer: &UiNode, above: Option<&Step>| path_means(key, &layer.name, above);
        let area = self.root.layout.rect();
        self.first(&self.root, area, None, &is_bound)
            .or_else(|| self.first(&self.root, area, None, &is_named))
    }

    fn first<'a>(
        &'a self,
        layer: &'a UiNode,
        area: Rect,
        above: Option<&Step>,
        is_it: &impl Fn(&UiNode, Option<&Step>) -> bool,
    ) -> Option<(&'a UiNode, Rect)> {
        if is_it(layer, above) {
            return Some((layer, area));
        }
        let step = Step {
            name: &layer.name,
            is_host: layer.is_host() || self.is_set(layer),
            above,
        };
        let mut children = self.inside(layer);
        children.find_map(|child| self.first(child, area_in(child, area), Some(&step), is_it))
    }

    /// What spawns right in `layer`.
    fn inside<'a>(&'a self, layer: &'a UiNode) -> impl Iterator<Item = &'a UiNode> {
        let (children, variants) = if self.is_set(layer) {
            (&[][..], &self.variants[..])
        } else {
            (&layer.children[..], &[][..])
        };
        let variants = variants.iter().map(|variant| &variant.root);
        let all = children.iter().chain(variants);
        all.filter(|child| !child.is_skipped())
    }

    /// Whether `layer` is the root of this component set.
    pub fn is_set(&self, layer: &UiNode) -> bool {
        ptr::eq(layer, &self.root) && !self.variants.is_empty()
    }
}

fn area_in(child: &UiNode, parent: Rect) -> Rect {
    let rect = child.layout.rect();
    Rect {
        x: parent.x + rect.x,
        y: parent.y + rect.y,
        ..rect
    }
}
