//! Parts of a file that stand in nodes of another tree, as large as fits.

use std::sync::Arc;

use bevy::prelude::*;
use bevy::ui::{BackgroundGradient, Outline};
use figcraft_bevy_schema::{
    AxisSizing, Constraints, DocumentDeps, HConstraint, LayoutSpec, Rect, SizeLimits, UiNode,
    UiNodeKind, UiTree, UiTreeKind, VConstraint,
};

use super::scaled::scaled;
use super::spawner::Spawner;
use crate::arc::{ArcMaterial, UiArc};
use crate::asset::UiTreeAsset;
use crate::clip::RoundClip;
use crate::color::LIGHT;
use crate::filter::{Filtered, UiImageFilter, UiImageFilterMaterial};
use crate::gifts::Later;
use crate::inner_shadow::{InnerShadowMaterial, InnerShadows};
use crate::layer::{Layer, LayerMaterial};
use crate::nodes::{Known, Slot};
use crate::opacity::{Faded, UiOpacity};
use crate::paint::Above;
use crate::picture::{UiPictureFit, UiPictureLayers, UiPictureRoom};
use crate::place::Parent;
use crate::stroke::{GradientStroke, StrokeMaterial};
use crate::text::UiText;
use crate::variant::{UiVariantHost, UiVariantState};

const MIDDLE: Constraints = Constraints {
    horizontal: HConstraint::Center,
    vertical: VConstraint::Center,
};

/// A node of a file, as the root of a tree with only what it needs.
#[derive(Debug, Clone)]
pub(crate) struct Part(Arc<UiTreeAsset>);

impl PartialEq for Part {
    fn eq(&self, other: &Self) -> bool {
        let (one, other) = (&self.0, &other.0);
        Arc::ptr_eq(one, other)
            || (one.tree == other.tree && one.images == other.images && one.sets == other.sets)
    }
}

impl Part {
    /// The node of `asset` that `key` means as in [`super::spawn_ui_subtree`], or else its root.
    pub fn of(asset: &UiTreeAsset, key: Option<&str>) -> Option<Self> {
        let tree = &asset.tree;
        let node = match key {
            Some(key) => tree.find(key)?,
            None => &tree.root,
        };
        let mut root = node.clone();
        root.visible = true;
        if tree.is_set(node) {
            let variants = tree.variants.iter().map(|variant| variant.root.clone());
            root.children = variants.collect();
            root.node_kind = UiNodeKind::ComponentVariantHost;
        }
        let Rect { width, height, .. } = root.layout.rect();
        let tree = UiTree {
            id: root.id.clone(),
            name: root.name.clone(),
            kind: UiTreeKind::Component,
            design_size: [width, height],
            root,
            variants: Vec::new(),
        };
        let deps = DocumentDeps::of_tree(&tree);
        let images = deps.images.into_iter();
        let images = images.filter_map(|path| asset.images.get_key_value(&path));
        let sets = deps.trees.into_iter();
        let sets = sets.filter_map(|path| asset.sets.get_key_value(&path));
        Some(Self(Arc::new(UiTreeAsset {
            images: images
                .map(|(path, it)| (path.clone(), it.clone()))
                .collect(),
            sets: sets.map(|(path, it)| (path.clone(), it.clone())).collect(),
            tree,
        })))
    }

    pub fn root(&self) -> &UiNode {
        &self.0.tree.root
    }

    /// The part as large as fits in the middle of `room`, and its scale.
    fn fitted(&self, room: Vec2) -> (UiNode, f32) {
        let Rect { width, height, .. } = self.root().layout.rect();
        let size = Vec2::new(width, height);
        let scale = if size.min_element() > 0.0 {
            (room / size).min_element()
        } else {
            1.0
        };
        let mut root = scaled(self.root(), scale);
        let size = size * scale;
        let corner = (room - size) * 0.5;
        root.layout = placed(
            root.layout,
            Rect {
                x: corner.x,
                y: corner.y,
                width: size.x,
                height: size.y,
            },
        );
        (root, scale)
    }
}

/// `layout` at `at` in a box, whose middle it follows.
fn placed(layout: LayoutSpec, at: Rect) -> LayoutSpec {
    let mut layout = layout;
    let LayoutSpec::Flex {
        width_sizing,
        height_sizing,
        limits,
        rect,
        pin,
        ..
    } = &mut layout
    else {
        return LayoutSpec::absolute(at, MIDDLE);
    };
    *width_sizing = AxisSizing::Fixed(at.width);
    *height_sizing = AxisSizing::Fixed(at.height);
    *limits = SizeLimits::default();
    *rect = at;
    *pin = Some(MIDDLE.into());
    layout
}

impl Spawner<'_, '_, '_> {
    /// Spawns `spec` as `node` with `part` in it instead of its own paint and children.
    pub(super) fn slot(
        &mut self,
        spec: &UiNode,
        mut node: Node,
        above: Above,
        part: &Part,
    ) -> Entity {
        let slot = Slot::of(spec, above);
        empty(&mut node, slot);
        let entity = self.commands.spawn(node).id();
        let trail = self.enter(entity, spec, false, above);
        self.fit(entity, slot, part);
        self.trail = trail;
        entity
    }

    /// Spawns `part` in `entity`, which is empty and which the trail leads into.
    fn fit(&mut self, entity: Entity, slot: Slot, part: &Part) {
        let Above { opacity, clip } = slot.above;
        let is_layer = opacity < 1.0;
        let above = Above {
            opacity: if is_layer { 1.0 } else { opacity },
            clip,
        };
        let (root, scale) = part.fitted(slot.size);
        let room = Parent::room(slot.size);
        let child = self.within(&part.0, scale, |inner| inner.child(&root, room, above));
        self.later.lock().fitted.insert(entity, part.clone());
        let mut entity = self.commands.entity(entity);
        entity.add_child(child);
        if is_layer {
            entity.insert(Layer::new(opacity, LIGHT));
        }
    }
}

/// Leaves of `node` only its place and its size, which its content does not set any more.
fn empty(node: &mut Node, slot: Slot) {
    node.border = UiRect::ZERO;
    node.border_radius = BorderRadius::ZERO;
    node.overflow = Overflow::visible();
    let [is_wide, is_high] = slot.hugs;
    if is_wide {
        node.width = px(slot.size.x);
    }
    if is_high {
        node.height = px(slot.size.y);
    }
}

/// All that a node may draw with or hold its content by.
type Content = (
    (
        BackgroundGradient,
        Outline,
        BoxShadow,
        ImageNode,
        Filtered,
        UiImageFilter,
        MaterialNode<UiImageFilterMaterial>,
        UiPictureFit,
        UiPictureLayers,
        UiPictureRoom,
        RoundClip,
    ),
    (UiArc, MaterialNode<ArcMaterial>),
    (GradientStroke, MaterialNode<StrokeMaterial>),
    (InnerShadows, MaterialNode<InnerShadowMaterial>),
    (Layer, MaterialNode<LayerMaterial>, Faded),
    (UiText, UiVariantHost, UiVariantState),
);

/// Puts `part` into `entity`, a node that is here with a content of its own.
pub(crate) fn swap(
    commands: &mut Commands,
    later: &Later,
    entity: Entity,
    known: Known,
    part: &Part,
) {
    let slot = known.slot;
    let mut node = commands.entity(entity);
    node.despawn_children()
        .remove::<Content>()
        .insert((BackgroundColor::default(), BorderColor::default()));
    node.entry::<Node>()
        .and_modify(move |mut node| empty(&mut node, slot));
    let mut spawner = Spawner::new(commands, &part.0, later.clone());
    spawner.trail = known.inside;
    spawner.fit(entity, slot, part);
    let nodes = spawner.nodes;
    // Its content is new, so it takes the fade of what is above it.
    commands
        .entity(entity)
        .entry::<UiOpacity>()
        .and_modify(|mut opacity| opacity.set_changed())
        .or_default();
    later.add(nodes, commands);
}
