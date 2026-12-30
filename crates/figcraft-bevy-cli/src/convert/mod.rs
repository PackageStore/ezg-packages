//! Layers of a design as the trees the runtime spawns.

mod layout;
mod notes;
mod paint;
mod text;
mod variants;

use std::collections::{BTreeSet, HashMap, HashSet};

use anyhow::{Context, Result};
use figcraft_bevy_schema::{
    CornerRadii, LayoutSpec, Rect, SafeAreaAnchor, UiNode, UiNodeKind, UiTree, UiTreeKind,
    UiVariant, VConstraint,
};
use serde::de::value::{Error, StrDeserializer};
use serde::de::{DeserializeOwned, IntoDeserializer};

use self::layout::{Parent, is_slanted, layout_of, transform_of};
pub use self::notes::Notes;
pub use self::text::style_token;
use crate::archive::FigCraftArchive;
use crate::assets::Assets;
use crate::drawing::Drawing;
use crate::images::PictureStore;
use crate::raw::{NodeId, RawNode};
use crate::resolve::Layer;
use crate::shapes::own_radii;

/// Types whose box is what they draw. An ellipse is a round one.
pub(crate) const BOXES: [&str; 5] = ["frame", "rectangle", "component", "instance", "ellipse"];
/// Types that draw nothing of their own.
const HOLDERS: [&str; 3] = ["group", "section", "slice"];

/// The value of a schema enum: FigCraft writes the same names.
fn named<T: DeserializeOwned>(name: &str) -> Result<T> {
    let name: StrDeserializer<Error> = name.into_deserializer();
    Ok(T::deserialize(name)?)
}

fn named_or_default<T: Default + DeserializeOwned>(name: &str) -> Result<T> {
    if name.is_empty() {
        return Ok(T::default());
    }
    named(name)
}

pub struct Converter<'a> {
    archive: &'a FigCraftArchive,
    pub store: PictureStore<'a>,
    pub assets: Assets,
    pub notes: Notes,
    /// By family and style.
    pub fonts: BTreeSet<String>,
    /// Files of the component sets that are exported too. A host of one of them points to it for the variants it does
    /// not show, instead of holding them all.
    pub set_files: HashMap<NodeId, String>,
    /// Names of layers that no tree holds.
    pub exclude_layers: HashSet<String>,
    /// Whether the layer that is read now stands in a variant that does not show.
    is_in_hidden: bool,
    /// Variants as every host that does not show them holds them.
    hidden: HashMap<NodeId, Option<UiNode>>,
}

impl<'a> Converter<'a> {
    pub fn new(archive: &'a FigCraftArchive, assets: Assets) -> Self {
        Self {
            archive,
            store: PictureStore::new(archive),
            assets,
            notes: Notes::default(),
            fonts: BTreeSet::new(),
            set_files: HashMap::new(),
            exclude_layers: HashSet::new(),
            is_in_hidden: false,
            hidden: HashMap::new(),
        }
    }

    /// `None` for a layer that the design marks as a placeholder or `exclude_layers` names.
    pub fn tree(&mut self, id: NodeId, kind: UiTreeKind) -> Result<Option<UiTree>> {
        let layer = self.archive.document.layer_tree(id)?;
        self.notes.tree = layer.node.name().to_string();
        if kind == UiTreeKind::ComponentSet {
            return self.set(&layer).map(Some);
        }
        let parent = match kind {
            UiTreeKind::Screen => Parent::SafeArea,
            _ => Parent::Game,
        };
        let root = self.node(&layer, parent)?;
        Ok(root.map(|root| tree_of(&layer, kind, root.layout.rect(), root, Vec::new())))
    }

    fn node(&mut self, layer: &Layer, parent: Parent) -> Result<Option<UiNode>> {
        let bind = layer.node.bind().unwrap_or_default();
        if bind.is_placeholder_skipped() || self.exclude_layers.contains(layer.node.name()) {
            return Ok(None);
        }
        if let Some(host) = self.host(layer, parent)? {
            return Ok(Some(host));
        }
        self.plain(layer, parent).map(Some)
    }

    /// The layer as one node, with those below it.
    fn plain(&mut self, layer: &Layer, parent: Parent) -> Result<UiNode> {
        let raw = &layer.node;
        let layer_name = || format!("layer {} ({})", raw.name(), raw.id);
        let layout = self.layout(raw, parent).with_context(layer_name)?;
        let mut node = UiNode::new(raw.id.to_string(), raw.name(), kind_of(layer), layout);
        node.visible = raw.visible.unwrap_or(true);
        node.opacity = raw.opacity.unwrap_or(1.0);
        node.clip_children = raw.clip.unwrap_or(false);
        node.transform = transform_of(raw, parent);
        node.bind = raw.bind();
        self.note_lost(raw);
        let bind = raw.bind().unwrap_or_default();
        // The game keeps the words of a text without paint.
        if bind.rect_only || bind.no_paint && raw.type_name() != "text" {
            self.unpainted(layer, &mut node).with_context(layer_name)?;
        } else {
            self.look(layer, &mut node).with_context(layer_name)?;
            self.note_lost_effects(raw, &node);
        }
        if !bind.rect_only {
            self.children(layer, parent, &mut node)?;
        }
        Ok(node)
    }

    fn layout(&mut self, raw: &RawNode, parent: Parent) -> Result<LayoutSpec> {
        let layout = layout_of(raw, parent)?;
        let pin = layout.pin().unwrap_or_default();
        let is_guess = matches!(parent, Parent::Screen { .. })
            && pin.constraints.vertical == VConstraint::Top
            && pin.safe_area_anchor != SafeAreaAnchor::Top;
        let guess = "constraint top, held where it stands: at the bottom or over the whole screen";
        self.notes.add_all(raw, &[(guess, is_guess)]);
        Ok(layout)
    }

    /// What the layer itself draws.
    fn look(&mut self, layer: &Layer, node: &mut UiNode) -> Result<()> {
        let type_name = layer.node.type_name();
        if HOLDERS.contains(&type_name) {
            return Ok(());
        }
        if type_name == "text" {
            node.text = Some(self.text(layer)?);
            return Ok(());
        }
        if let Some(arc) = Self::arc(layer) {
            node.fills = vec![arc];
            return Ok(());
        }
        if let Some(drawing) = Drawing::of(layer, &self.archive.document)? {
            self.drawn(drawing, node);
            return Ok(());
        }
        if !BOXES.contains(&type_name) {
            self.notes
                .add("star, polygon, line or other shape", &layer.node);
            return Ok(());
        }
        node.radii = radii_of(layer);
        node.fills = self.fills(layer)?;
        node.stroke = self.stroke(layer)?;
        if layer.is_plate() {
            node.fills.push(self.plate(layer)?);
            return Ok(());
        }
        node.shadows = paint::shadows(layer, node);
        node.inner_shadows = paint::inner_shadows(layer);
        Ok(())
    }

    /// What the box of a layer owes to a paint that the game does not show: its corners clip, its stroke takes room and
    /// one of colours alone spans a wider screen. Pictures stay out.
    fn unpainted(&mut self, layer: &Layer, node: &mut UiNode) -> Result<()> {
        if !BOXES.contains(&layer.node.type_name()) {
            return Ok(());
        }
        node.radii = radii_of(layer);
        node.stroke = self.stroke(layer)?;
        if layer.node.image_fill().is_none() && !layer.is_plate() {
            node.fills = self.fills(layer)?;
        }
        Ok(())
    }

    /// The slices of a plate are its picture, not its children.
    fn children(&mut self, layer: &Layer, parent: Parent, node: &mut UiNode) -> Result<()> {
        if layer.is_plate() {
            return Ok(());
        }
        let inside = match parent {
            _ if layer.node.flow().is_some() => Parent::AutoLayout,
            Parent::SafeArea => Parent::Screen {
                height: node.layout.rect().height,
                layers: &layer.children,
            },
            _ => Parent::Box,
        };
        for child in &layer.children {
            node.children.extend(self.node(child, inside)?);
        }
        Ok(())
    }

    fn note_lost(&mut self, node: &RawNode) {
        let blend = node.blend.as_deref().unwrap_or("normal");
        let mode = node.layout.as_ref().map(|layout| layout.mode.as_str());
        let lost = [
            ("slanted layer", is_slanted(node)),
            ("blend mode", !matches!(blend, "normal" | "passThrough")),
            ("mask", node.is_mask == Some(true)),
            ("grid layout", mode == Some("grid")),
            (
                "smooth corners",
                node.corners.is_some_and(|corners| corners.smoothing > 0.0),
            ),
        ];
        self.notes.add_all(node, &lost);
    }

    fn note_lost_effects(&mut self, raw: &RawNode, node: &UiNode) {
        let seen = raw.effects.iter().flatten().filter(|it| it.is_seen());
        let text = node.text.as_ref();
        let has_text_shadow = text.is_some_and(|text| text.style.shadow.is_some());
        let of_box = node.shadows.len() + node.inner_shadows.len();
        let shown = of_box + usize::from(has_text_shadow);
        self.notes
            .add_all(raw, &[("shadow or blur", seen.count() > shown)]);
    }
}

fn tree_of(
    layer: &Layer,
    kind: UiTreeKind,
    size: Rect,
    root: UiNode,
    variants: Vec<UiVariant>,
) -> UiTree {
    UiTree {
        id: layer.node.id.to_string(),
        name: layer.node.name().to_string(),
        kind,
        design_size: [size.width, size.height],
        root,
        variants,
    }
}

fn radii_of(layer: &Layer) -> CornerRadii {
    own_radii(layer).map(|radius| radius as f32).into()
}

fn kind_of(layer: &Layer) -> UiNodeKind {
    if layer.is_plate() {
        return UiNodeKind::NineSlice;
    }
    if layer.children.is_empty() && layer.node.image_fill().is_some() {
        return UiNodeKind::Image;
    }
    match layer.node.type_name() {
        "text" => UiNodeKind::Text,
        "group" => UiNodeKind::Group,
        "instance" => UiNodeKind::Instance,
        "frame" | "component" | "section" => UiNodeKind::Frame,
        _ => UiNodeKind::Shape,
    }
}
