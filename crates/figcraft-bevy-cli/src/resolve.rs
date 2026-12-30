//! Reads through mirrors: an instance and every layer inside it store only what differs from their source.

use anyhow::{Context, Result, bail};
use figcraft_bevy_schema::BindSpec;

use crate::geometry::{Affine, Bounds};
use crate::raw::{NodeId, RawDocument, RawKind, RawNode};

/// Mirrors of mirrors nest as deep as components do. More than this is a loop.
const MAX_SOURCE_DEPTH: usize = 64;

/// A resolved layer with its place on the page.
#[derive(Debug, Clone)]
pub struct Layer {
    pub node: RawNode,
    pub world: Affine,
    pub bounds: Bounds,
    pub children: Vec<Layer>,
}

impl RawNode {
    pub fn name(&self) -> &str {
        self.name.as_deref().unwrap_or_default()
    }

    /// `frame`, `text`, `component`, `instance`, ... Empty on an unresolved mirror that does not say.
    pub fn type_name(&self) -> &str {
        self.node_type.as_deref().unwrap_or_default()
    }

    pub fn is_visible(&self) -> bool {
        self.visible.unwrap_or(true) && self.opacity != Some(0.0)
    }

    pub fn plugin_value(&self, key: &str) -> Option<&str> {
        self.plugin_data.as_ref()?.get(key).map(String::as_str)
    }

    pub fn bind(&self) -> Option<BindSpec> {
        BindSpec::from_plugin_data(self.plugin_data.as_ref()?)
    }

    pub fn size(&self) -> [f64; 2] {
        [self.width, self.height].map(Option::unwrap_or_default)
    }

    pub fn local_matrix(&self) -> Affine {
        self.transform.map_or(Affine::IDENTITY, Affine)
    }

    /// Lifts the content of `kind` to the layer, where a layer that is no mirror keeps it.
    fn flatten_kind(&mut self) {
        let Some(RawKind {
            node_type,
            characters,
            style,
            runs,
            auto_resize,
            align_h,
            align_v,
            leading_trim,
            network,
            vector_ref,
            start,
            sweep,
            inner,
            component: _,
            props: _,
        }) = self.kind.clone()
        else {
            return;
        };
        // The words of a mirror come with all that sets them: a trim they do not name is none.
        let no_trim = (node_type == "text").then(String::new);
        self.leading_trim = leading_trim.or(self.leading_trim.take()).or(no_trim);
        self.node_type = Some(node_type);
        if characters.is_some() {
            // Words of its own come with their runs: none written means none, not those of the source.
            self.runs = Some(runs);
        }
        self.characters = characters.or(self.characters.take());
        self.style = style.or(self.style.take());
        self.auto_resize = auto_resize.or(self.auto_resize.take());
        self.align_h = align_h.or(self.align_h.take());
        self.align_v = align_v.or(self.align_v.take());
        if network.is_some() || vector_ref.is_some() {
            (self.network, self.vector_ref) = (network, vector_ref);
        }
        self.start = start.or(self.start);
        self.sweep = sweep.or(self.sweep);
        self.inner = inner.or(self.inner);
    }

    /// Takes over every property this layer does not have itself. Identity and children are its own.
    fn inherit(&mut self, source: &RawNode) {
        if self.network.is_none() && self.vector_ref.is_none() {
            self.network.clone_from(&source.network);
            self.vector_ref = source.vector_ref;
        }
        macro_rules! inherit {
            ($($field:ident),* $(,)?) => {
                $(if self.$field.is_none() { self.$field.clone_from(&source.$field); })*
            };
        }
        inherit!(
            node_type,
            name,
            description,
            kind,
            transform,
            width,
            height,
            visible,
            opacity,
            clip,
            corners,
            fills,
            strokes,
            stroke,
            effects,
            blend,
            is_mask,
            layout,
            child_layout,
            constraints,
            characters,
            style,
            runs,
            auto_resize,
            align_h,
            align_v,
            leading_trim,
            start,
            sweep,
            inner,
            props,
            prop_refs,
            bound,
            styles,
            plugin_data,
        );
    }
}

impl RawDocument {
    pub fn node(&self, id: NodeId) -> Result<&RawNode> {
        self.nodes
            .get(&id)
            .with_context(|| format!("layer {id} is not in the document"))
    }

    /// The layer with everything it takes from its sources filled in.
    pub fn resolve(&self, id: NodeId) -> Result<RawNode> {
        let mut resolved = self.node(id)?.clone();
        resolved.flatten_kind();
        let mut next = resolved.source.filter(|_| resolved.mirror);
        for _ in 0..MAX_SOURCE_DEPTH {
            let Some(source_id) = next else {
                return Ok(resolved);
            };
            let mut source = self
                .node(source_id)
                .with_context(|| format!("source of layer {id}"))?
                .clone();
            source.flatten_kind();
            resolved.inherit(&source);
            next = source.source.filter(|_| source.mirror);
        }
        bail!("the sources of layer {id} form a loop")
    }

    /// The layer and everything below it, placed on its page.
    pub fn layer_tree(&self, id: NodeId) -> Result<Layer> {
        let mut world = Affine::IDENTITY;
        let mut above = self.node(id)?.parent;
        while let Some(parent_id) = above {
            let parent = self.resolve(parent_id)?;
            world = parent.local_matrix().then(&world);
            above = parent.parent;
        }
        self.layer_in(id, &world)
    }

    fn layer_in(&self, id: NodeId, parent: &Affine) -> Result<Layer> {
        let node = self.resolve(id)?;
        let world = parent.then(&node.local_matrix());
        let [width, height] = node.size();
        let bounds = world.bounds_of(width, height);
        let children = node
            .children
            .iter()
            .map(|child| self.layer_in(*child, &world))
            .collect::<Result<_>>()?;
        Ok(Layer {
            node,
            world,
            bounds,
            children,
        })
    }
}
