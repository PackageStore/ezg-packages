//! Component sets: a host shows one variant.

use bevy::asset::{AssetPath, RecursiveDependencyLoadState};
use bevy::ecs::entity::EntityHashSet;
use bevy::ecs::system::SystemState;
use bevy::log::warn;
use bevy::prelude::*;
use figcraft_bevy_schema::{VariantProps, variant_parts};

use crate::asset::UiTreeAsset;
use crate::bind::show;
use crate::gifts::Later;
use crate::paint::Above;
use crate::spawn::spawn_variant;
use crate::trail::Trail;

/// The state a [`UiVariantHost`] shows: `Cooldown`, `State=Cooldown` or `Type=Ally, HP=Low`.
///
/// What it does not name stays as it is, so `HP=Low` keeps an ally an ally. A value without its
/// property is the one of the first property that has it.
#[derive(Component, Debug, Clone, Default, PartialEq, Eq, Deref, DerefMut)]
pub struct UiVariantState(pub String);

impl<T: Into<String>> From<T> for UiVariantState {
    fn from(state: T) -> Self {
        Self(state.into())
    }
}

/// Holds variants of a component set as children, all but one with `Display::None`.
///
/// Those of a set with a file of its own spawn when they first show, at once where the file is
/// loaded already. [`UiDress::with`](crate::UiDress::with) and
/// [`SpawnedUi::with_bound`](crate::SpawnedUi::with_bound) reach their nodes.
#[derive(Component, Debug, Clone)]
#[require(UiVariantState)]
pub struct UiVariantHost {
    variants: Vec<(VariantProps, Entity)>,
    shown: usize,
    set: Option<VariantSet>,
}

/// The file with the variants that are not here yet.
#[derive(Debug, Clone)]
pub(crate) struct VariantSet {
    pub path: AssetPath<'static>,
    pub stand: Stand,
    /// Of the variants.
    pub trail: Trail,
    pub later: Later,
    pub file: SetFile,
}

#[derive(Debug, Clone, Default)]
pub(crate) enum SetFile {
    /// No state has asked for a variant.
    #[default]
    Unasked,
    /// The state stays as it was until the file is here.
    Loading(Handle<UiTreeAsset>),
    /// Loaded, or it never will be.
    Settled(Handle<UiTreeAsset>),
}

/// How a node stands in its parent, and variants in their host.
#[derive(Debug, Clone, Copy)]
pub(crate) struct Stand {
    /// Whether the parent sets the width and the height.
    pub stretched: [bool; 2],
    /// As wide as every screen.
    pub is_wide: bool,
    pub above: Above,
    /// How large those of the file of the set are drawn.
    pub scale: f32,
}

impl VariantSet {
    /// Asks for the file. `None` while it loads. A picture that is missing does not hold it up.
    fn load(&mut self, server: &AssetServer) -> Option<Handle<UiTreeAsset>> {
        let file = match &self.file {
            SetFile::Settled(file) => return Some(file.clone()),
            SetFile::Loading(file) => file.clone(),
            SetFile::Unasked => server.load(self.path.clone()),
        };
        let state = server.recursive_dependency_load_state(&file);
        let is_settled = matches!(
            state,
            RecursiveDependencyLoadState::Loaded | RecursiveDependencyLoadState::Failed(_)
        );
        self.file = if is_settled {
            SetFile::Settled(file.clone())
        } else {
            SetFile::Loading(file.clone())
        };
        is_settled.then_some(file)
    }
}

impl UiVariantHost {
    pub(crate) fn new(
        variants: Vec<(VariantProps, Entity)>,
        shown: usize,
        set: Option<VariantSet>,
    ) -> Self {
        Self {
            variants,
            shown,
            set,
        }
    }

    /// Root of the variant that shows.
    pub fn shown(&self) -> Option<Entity> {
        self.variants.get(self.shown).map(|(_, root)| *root)
    }

    fn props(&self) -> Option<&VariantProps> {
        self.variants.get(self.shown).map(|(props, _)| props)
    }

    fn is_loading(&self) -> bool {
        let file = self.set.as_ref().map(|set| &set.file);
        matches!(file, Some(SetFile::Loading(_)))
    }

    /// Whether `state` names all it wants and that is what shows.
    fn is_in(&self, state: &str) -> bool {
        let shown = self.props();
        variant_parts(state).all(|(name, value)| {
            let is = name.and_then(|name| shown?.get(name));
            is.is_some_and(|is| is == value)
        })
    }

    fn position(&self, wanted: &VariantProps) -> Option<usize> {
        self.variants.iter().position(|(props, _)| props == wanted)
    }

    fn find_here(&self, state: &str) -> Option<usize> {
        let all = self.variants.iter().map(|(props, _)| props);
        find(all, self.props()?, state)
    }

    /// The variant `state` means among those of `file`. It spawns when it is not here yet.
    fn fetch(
        &mut self,
        file: &UiTreeAsset,
        state: &str,
        commands: &mut Commands,
        host: Entity,
    ) -> Option<usize> {
        let all = &file.tree.variants;
        let wanted = find(all.iter().map(|it| &it.props), self.props()?, state)?;
        let wanted = &all[wanted];
        if let Some(known) = self.position(&wanted.props) {
            return Some(known);
        }
        let root = spawn_variant(commands, file, &wanted.root, self.set.as_ref()?);
        commands.entity(host).add_child(root);
        self.variants.push((wanted.props.clone(), root));
        Some(self.variants.len() - 1)
    }

    fn show(&mut self, shown: usize, nodes: &mut Query<&mut Node>) {
        self.shown = shown;
        for (i, (_, root)) in self.variants.iter().enumerate() {
            if let Ok(mut node) = nodes.get_mut(*root) {
                show(&mut node, i == shown);
            }
        }
    }
}

/// Place of the variant `state` means in `all` when the one of `shown` shows.
pub(crate) fn find<'a>(
    all: impl Iterator<Item = &'a VariantProps> + Clone,
    shown: &VariantProps,
    state: &str,
) -> Option<usize> {
    let mut wanted = shown.clone();
    for (name, value) in variant_parts(state) {
        let mut props = all.clone().flatten();
        let name = match name {
            Some(name) => name,
            None => props.find(|(_, it)| it.as_str() == value)?.0,
        };
        wanted.insert(name.into(), value.into());
    }
    { all }.position(|props| *props == wanted)
}

type Hosts = (
    Entity,
    &'static mut UiVariantHost,
    Ref<'static, UiVariantState>,
);
type Params<'w, 's> = (
    Commands<'w, 's>,
    Res<'w, AssetServer>,
    Res<'w, Assets<UiTreeAsset>>,
    Query<'w, 's, Hosts>,
    Query<'w, 's, &'static mut Node>,
);

/// How many hosts, each in a variant of the one before, settle in one frame.
const DEPTH: usize = 8;

/// A variant that spawns may hold hosts with a state of their own. They are here once the commands
/// have run, and show it in the same frame.
pub(crate) fn show_variants(
    world: &mut World,
    params: &mut SystemState<Params<'static, 'static>>,
) -> Result {
    let mut waiting = EntityHashSet::default();
    for _ in 0..DEPTH {
        if !show_asked(params.get_mut(world)?, &mut waiting) {
            break;
        }
        params.apply(world);
    }
    Ok(())
}

/// Whether a variant spawned. Those `waiting` for a file have asked for it in this frame.
fn show_asked(params: Params, waiting: &mut EntityHashSet) -> bool {
    let (mut commands, server, files, mut hosts, mut nodes) = params;
    let mut has_new = false;
    for (entity, mut host, state) in &mut hosts {
        let is_asked = state.is_changed() || (host.is_loading() && waiting.insert(entity));
        if !is_asked || host.is_in(&state) {
            continue;
        }
        let known = host.variants.len();
        let found = match &mut host.set {
            None => host.find_here(&state),
            Some(set) => {
                let Some(file) = set.load(&server) else {
                    continue;
                };
                let file = files.get(&file);
                file.and_then(|file| host.fetch(file, &state, &mut commands, entity))
            }
        };
        has_new |= host.variants.len() > known;
        match found {
            Some(found) => host.show(found, &mut nodes),
            None => warn!("no variant is `{}`", state.0),
        }
    }
    has_new
}
