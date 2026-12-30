//! Spawns the nodes of one file.

use std::{mem, ptr};

use bevy::prelude::*;
use bevy::ui::{LayoutConfig, OverflowClipMargin};
use figcraft_bevy_schema::{UiNode, UiTree, UiTreeKind, variant_props};

use super::sets::Sets;
use crate::arc::UiArc;
use crate::asset::UiTreeAsset;
use crate::bind::{SpawnedUi, display};
use crate::color::{LIGHT, ground_of};
use crate::gifts::Later;
use crate::hooks::call;
use crate::layer::Layer;
use crate::nodes::{Known, Nodes, Slot};
use crate::opacity::UiOpacity;
use crate::paint::{Above, paint, radius};
use crate::picture::{Room, UiPictureRoom};
use crate::place::{
    Parent, border, box_alone, is_wide_in, node_alone, node_in, node_over_all, place_in,
    stretched_in, ui_transform,
};
use crate::text::{is_pile, spawn_text};
use crate::trail::Trail;
use crate::variant::Stand;

/// Above a tree that the game places.
const ALONE: Above = Above {
    opacity: 1.0,
    clip: None,
};

/// A screen over a view of the game.
pub(super) struct Overlay<'a> {
    /// Shows no paint of its own.
    pub root: &'a UiNode,
    /// Names or binds of the children of the root that spawn. `None` is all of them.
    pub layers: Option<Vec<&'a str>>,
}

pub(super) struct Spawner<'a, 'w, 's> {
    pub commands: &'a mut Commands<'w, 's>,
    /// Holds what spawns now.
    pub asset: &'a UiTreeAsset,
    /// `None` where a host shows its sample first.
    pub sets: Option<&'a Sets<'a>>,
    pub nodes: Nodes,
    pub later: Later,
    /// Of what spawns now.
    pub trail: Trail,
    pub overlay: Option<Overlay<'a>>,
    /// How large the nodes of `asset` are drawn.
    pub scale: f32,
    /// Of the node that spawns next, when something is around it.
    room: Option<Room>,
}

impl<'a, 'w, 's> Spawner<'a, 'w, 's> {
    pub fn new(commands: &'a mut Commands<'w, 's>, asset: &'a UiTreeAsset, later: Later) -> Self {
        Self {
            commands,
            asset,
            sets: None,
            nodes: Nodes::default(),
            later,
            trail: Trail::default(),
            overlay: None,
            scale: 1.0,
            room: None,
        }
    }

    /// Bevy rounds the place of every box in its parent, so the halves of nested boxes add up to whole
    /// pixels. FigCraft draws a box where it is.
    pub fn finish(self, root: Entity) -> SpawnedUi {
        let exact = LayoutConfig {
            use_rounding: false,
        };
        self.commands
            .entity(root)
            .insert((UiOpacity::default(), exact));
        let calls = self.later.lock().gifts.hooks.calls(&self.nodes);
        call(calls, self.commands);
        SpawnedUi::new(root, self.nodes, self.later)
    }

    pub fn tree(&mut self, tree: &UiTree) -> Entity {
        let root = &tree.root;
        if tree.kind == UiTreeKind::Screen {
            let inside = Parent::screen(root, tree.design_size);
            return self.node(root, node_over_all(&root.layout), inside, ALONE);
        }
        if tree.variants.is_empty() {
            return self.node(root, node_alone(&root.layout), Parent::of(root), ALONE);
        }
        let variants = tree.variants.iter();
        let variants = variants.map(|variant| (variant.props.clone(), &variant.root));
        self.host(root, Node::default(), variants.collect(), self.alone())
    }

    /// The game places it.
    fn alone(&self) -> Stand {
        Stand {
            stretched: [false; 2],
            is_wide: false,
            above: ALONE,
            scale: self.scale,
        }
    }

    pub fn child(&mut self, spec: &UiNode, parent: Parent, above: Above) -> Entity {
        let mut node = if spec.is_host() {
            place_in(spec, parent)
        } else {
            node_in(spec, parent)
        };
        node.display = display(self.later.is_shown(spec, &self.trail));
        let stand = Stand {
            stretched: stretched_in(spec, parent),
            is_wide: is_wide_in(spec, parent),
            above,
            scale: self.scale,
        };
        self.spawn_as(spec, node, stand)
    }

    /// `spec` without what is above it in the design file.
    pub fn part(&mut self, spec: &UiNode) -> Entity {
        let tree = &self.asset.tree;
        if tree.is_set(spec) {
            return self.tree(tree);
        }
        let node = if spec.is_host() {
            box_alone(&spec.layout)
        } else {
            node_alone(&spec.layout)
        };
        self.spawn_as(spec, node, self.alone())
    }

    /// Spawns `spec` as `node`. A host with a width of its own counts as no wide one: its variants keep
    /// to the left, as the design file shows them.
    fn spawn_as(&mut self, spec: &UiNode, node: Node, stand: Stand) -> Entity {
        let entity = if spec.is_host() {
            let variants = spec.children.iter();
            let variants = variants.map(|variant| (variant_props(&variant.name), variant));
            let [is_wide, is_high] = stand.stretched;
            let stand = Stand {
                stretched: [is_wide || spec.resized[0], is_high || spec.resized[1]],
                is_wide: stand.is_wide && !spec.resized[0],
                above: Above {
                    opacity: stand.above.opacity * spec.opacity,
                    ..stand.above
                },
                ..stand
            };
            self.host(spec, node, variants.collect(), stand)
        } else {
            let inside = Parent::across(spec, stand.is_wide);
            self.node(spec, node, inside, stand.above)
        };
        if let Some(transform) = spec.transform {
            let transform = ui_transform(transform);
            self.commands.entity(entity).insert(transform);
        }
        entity
    }

    /// Notes `entity` and goes on with what stands in it. Returns the trail to go back to.
    pub fn enter(&mut self, entity: Entity, spec: &UiNode, is_host: bool, above: Above) -> Trail {
        let inside = self.trail.below(spec, is_host, entity);
        let known = Known {
            inside: inside.clone(),
            slot: Slot::of(spec, above),
            room: self.room.take().unwrap_or_else(|| Room::of(spec)),
        };
        self.nodes.tag(self.commands, entity, spec, known);
        mem::replace(&mut self.trail, inside)
    }

    /// Runs `spawn` with the pictures and the sets of `asset`, whose nodes are drawn `scale` times as
    /// large.
    pub fn within<T>(
        &mut self,
        asset: &UiTreeAsset,
        scale: f32,
        spawn: impl FnOnce(&mut Spawner<'_, 'w, 's>) -> T,
    ) -> T {
        let mut inner = Spawner {
            commands: self.commands,
            asset,
            sets: self.sets,
            nodes: mem::take(&mut self.nodes),
            later: self.later.clone(),
            trail: self.trail.clone(),
            overlay: None,
            scale,
            room: None,
        };
        let spawned = spawn(&mut inner);
        self.nodes = inner.nodes;
        spawned
    }

    pub fn node(&mut self, spec: &UiNode, mut node: Node, inside: Parent, above: Above) -> Entity {
        let above = Above {
            opacity: above.opacity * spec.opacity,
            ..above
        };
        if let Some(part) = self.later.part(spec, &self.trail) {
            return self.slot(spec, node, above, &part);
        }
        node.border = px(border(spec)).into();
        node.border_radius = radius(spec);
        if spec.clip_children {
            node.overflow = Overflow::clip();
            node.overflow_clip_margin = OverflowClipMargin::border_box();
        }
        let entity = self.commands.spawn_empty().id();
        let trail = self.enter(entity, spec, false, above);
        let layer = layer_of(spec, above.opacity);
        let ink = Above {
            opacity: if layer.is_some() { 1.0 } else { above.opacity },
            ..above
        };
        self.fill(entity, spec, &mut node, inside, ink);
        self.trail = trail;
        let mut entity = self.commands.entity(entity);
        entity.insert(node);
        if let Some(layer) = layer {
            entity.insert(layer);
        }
        entity.id()
    }

    /// Spawns what is in `entity`, which the trail leads into.
    fn fill(
        &mut self,
        entity: Entity,
        spec: &UiNode,
        node: &mut Node,
        inside: Parent,
        above: Above,
    ) {
        let bind = spec.bind.as_ref();
        if bind.is_some_and(|bind| bind.rect_only) {
            return;
        }
        if let Some(text) = &spec.text {
            let words = self.later.words(spec, self.trail.above());
            let words = words.unwrap_or_else(|| text.characters.clone());
            let height = spec.layout.rect().height;
            let opacity = above.opacity;
            spawn_text(self.commands, entity, node, text, words, height, opacity);
            return;
        }
        let is_bare = bind.is_some_and(|bind| bind.no_paint) || self.overlay_of(spec).is_some();
        let mut children = if is_bare {
            Vec::new()
        } else {
            let given = self.later.picture(spec, self.trail.above());
            let known = self.nodes.known(entity);
            let is_whole = given.as_ref().is_some_and(|it| it.is_whole);
            let room = known.filter(|_| is_whole).map(|it| it.room);
            let (images, picture) = (&self.asset.images, given.map(|it| it.image));
            let layers = paint(self.commands, entity, spec, above, images, picture);
            if let Some(room) = room {
                let room = UiPictureRoom::new(room);
                self.commands.entity(entity).insert(room);
            }
            if let Some([from, to]) = self.later.turns(spec, self.trail.above()) {
                let mut entity = self.commands.entity(entity);
                let mut arc = entity.entry::<UiArc>();
                arc.and_modify(move |mut arc| arc.set_turns(from, to));
            }
            layers
        };
        let is_round_clip = spec.clip_children && !spec.radii.is_zero();
        let above = Above {
            clip: is_round_clip.then_some(entity).or(above.clip),
            ..above
        };
        for child in &spec.children {
            if self.spawns(child, spec) {
                self.room = Some(Room::within(spec, child));
                children.push(self.child(child, inside, above));
            }
        }
        self.commands.entity(entity).add_children(&children);
    }

    fn overlay_of(&self, spec: &UiNode) -> Option<&Overlay<'a>> {
        let overlay = self.overlay.as_ref();
        overlay.filter(|overlay| ptr::eq(overlay.root, spec))
    }

    fn spawns(&self, child: &UiNode, parent: &UiNode) -> bool {
        let layers = self.overlay_of(parent).and_then(|it| it.layers.as_ref());
        let is_named = |layer: &&str| child.name == *layer || child.bind_id() == Some(*layer);
        !child.is_skipped() && layers.is_none_or(|layers| layers.iter().any(is_named))
    }
}

/// The picture that `spec` fades in, where a part of it covers another.
fn layer_of(spec: &UiNode, opacity: f32) -> Option<Layer> {
    if opacity >= 1.0 {
        return None;
    }
    if let Some(text) = &spec.text {
        return is_pile(text).then(|| Layer::new(opacity, ground_of(text.color_srgb)));
    }
    let is_pile = !spec.children.is_empty() || !spec.inner_shadows.is_empty();
    is_pile.then(|| Layer::new(opacity, LIGHT))
}
