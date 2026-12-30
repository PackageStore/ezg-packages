//! Hosts of component sets and the variants in them.

use bevy::prelude::*;
use figcraft_bevy_schema::{UiNode, UiVariant, VariantProps};

use super::scaled::scaled;
use super::spawner::Spawner;
use crate::asset::UiTreeAsset;
use crate::bind::display;
use crate::opacity::UiOpacity;
use crate::place::{Parent, node_in_host};
use crate::variant::{SetFile, Stand, UiVariantHost, UiVariantState, VariantSet, find};

/// The variant a state means.
enum Pick<'a> {
    /// Its place among those the host brings along.
    Here(usize),
    /// One of the file of the set.
    InSet(&'a UiTreeAsset, &'a UiVariant),
}

/// Spawns `root`, a variant of `asset`, for a host whose tree is here already.
pub(crate) fn spawn_variant(
    commands: &mut Commands,
    asset: &UiTreeAsset,
    root: &UiNode,
    set: &VariantSet,
) -> Entity {
    let mut spawner = Spawner::new(commands, asset, set.later.clone());
    spawner.trail = set.trail.clone();
    spawner.scale = set.stand.scale;
    let entity = spawner.variant_of_set(root, set.stand);
    let nodes = spawner.nodes;
    // New, so it takes the fade of what is above it.
    commands.entity(entity).insert(UiOpacity::default());
    set.later.add(nodes, commands);
    entity
}

impl<'a> Spawner<'a, '_, '_> {
    /// Shows the variant of the state the game gave, or else the first visible one. One of the file of
    /// the set spawns alone: the file brings back all others. Without a file all of them stay here.
    pub(super) fn host(
        &mut self,
        spec: &UiNode,
        node: Node,
        variants: Vec<(VariantProps, &UiNode)>,
        stand: Stand,
    ) -> Entity {
        if let Some(part) = self.later.part(spec, &self.trail) {
            return self.slot(spec, node, stand.above, &part);
        }
        let host = self.commands.spawn(node).id();
        let state = self.later.state(spec, &self.trail);
        let sample = variants.iter().position(|(_, root)| root.visible);
        let sample = sample.unwrap_or_default();
        let pick = state.as_deref();
        let pick = pick.and_then(|state| self.pick(spec, &variants, sample, state));
        let trail = self.enter(host, spec, true, stand.above);
        let (roots, shown) = match pick {
            Some(Pick::InSet(file, UiVariant { props, root, .. })) => {
                let root = self.within(file, stand.scale, |it| it.variant_of_set(root, stand));
                (vec![(props.clone(), root)], 0)
            }
            Some(Pick::Here(shown)) => (self.variants(variants, shown, stand), shown),
            None => (self.variants(variants, sample, stand), sample),
        };
        let children: Vec<Entity> = roots.iter().map(|(_, root)| *root).collect();
        let host_of = UiVariantHost::new(roots, shown, self.set(spec, stand));
        self.trail = trail;
        let state = UiVariantState(state.unwrap_or_default());
        let mut entity = self.commands.entity(host);
        entity.add_children(&children).insert((host_of, state));
        host
    }

    /// The variant that `state` means where `sample` of `here` shows. `None` when there is none, or
    /// when the file of the set is not known yet.
    fn pick(
        &self,
        host: &UiNode,
        here: &[(VariantProps, &UiNode)],
        sample: usize,
        state: &str,
    ) -> Option<Pick<'a>> {
        let (shown, _) = here.get(sample)?;
        let props = here.iter().map(|(props, _)| props);
        let Some(path) = &host.component_set_path else {
            return find(props, shown, state).map(Pick::Here);
        };
        let file = self.sets?.get(path)?;
        let all = &file.tree.variants;
        let wanted = &all[find(all.iter().map(|it| &it.props), shown, state)?];
        // The one of the host may have words and pictures of its own.
        let known = { props }.position(|props| *props == wanted.props);
        Some(known.map_or(Pick::InSet(file, wanted), Pick::Here))
    }

    fn variants(
        &mut self,
        variants: Vec<(VariantProps, &UiNode)>,
        shown: usize,
        stand: Stand,
    ) -> Vec<(VariantProps, Entity)> {
        let roots = variants.into_iter().enumerate();
        let roots = roots.map(|(i, (props, root))| (props, self.variant(root, i == shown, stand)));
        roots.collect()
    }

    fn variant(&mut self, root: &UiNode, is_shown: bool, stand: Stand) -> Entity {
        let mut node = node_in_host(&root.layout, stand.stretched);
        node.display = display(is_shown);
        let inside = Parent::across(root, stand.is_wide);
        self.node(root, node, inside, stand.above)
    }

    /// `root` is as the file of the set has it.
    fn variant_of_set(&mut self, root: &UiNode, stand: Stand) -> Entity {
        self.variant(&scaled(root, stand.scale), true, stand)
    }

    fn set(&self, host: &UiNode, stand: Stand) -> Option<VariantSet> {
        let path = self.asset.sets.get(host.component_set_path.as_ref()?)?;
        Some(VariantSet {
            path: path.clone(),
            stand,
            trail: self.trail.clone(),
            later: self.later.clone(),
            file: SetFile::default(),
        })
    }
}
