//! Component sets in files of their own, and what a game does with them.

use std::time::{Duration, Instant};

use bevy::ecs::system::{IntoSystem, RunSystemOnce};
use bevy::prelude::*;
use figcraft_bevy::schema::*;
use figcraft_bevy::{UiTreeAsset, UiVariantHost};

use super::{app_with_files, component, frame, get, json, screen};

/// Runs the app until `is_done`.
pub fn run_until(app: &mut App, is_done: impl Fn(&App) -> bool) {
    let start = Instant::now();
    while !is_done(app) {
        assert!(
            start.elapsed() < Duration::from_secs(20),
            "it takes too long"
        );
        app.update();
        std::thread::sleep(Duration::from_millis(1));
    }
}

pub fn load(app: &mut App, path: &'static str) -> Handle<UiTreeAsset> {
    let handle = app.world().resource::<AssetServer>().load(path);
    run_until(app, |app| {
        let trees = app.world().resource::<Assets<UiTreeAsset>>();
        trees.contains(&handle)
    });
    handle
}

/// A game with the files `screen.ui.json` and `sets`, all of them loaded.
pub struct Game {
    pub app: App,
    pub screen: UiTreeAsset,
    /// Of the sets, in their order.
    pub sets: Vec<Handle<UiTreeAsset>>,
}

impl Game {
    pub fn new(children: Vec<UiNode>, sets: Vec<(&'static str, UiTree)>) -> Self {
        let mut files = vec![("screen.ui.json", json(&screen(children)))];
        files.extend(sets.iter().map(|(path, set)| (*path, json(set))));
        let mut app = app_with_files(files);
        let screen = load(&mut app, "screen.ui.json");
        let paths = sets.iter().map(|(path, _)| *path);
        let sets: Vec<_> = paths.map(|path| load(&mut app, path)).collect();
        run_until(&mut app, |app| {
            let server = app.world().resource::<AssetServer>();
            let mut states = sets
                .iter()
                .map(|set| server.recursive_dependency_load_state(set));
            // A picture that is missing holds up no set.
            states.all(|state| !state.is_loading())
        });
        let trees = app.world().resource::<Assets<UiTreeAsset>>();
        let screen = trees.get(&screen).expect("a screen").clone();
        Self { app, screen, sets }
    }

    /// Runs `system` as one of the game, with its commands.
    pub fn run<T: 'static, M>(&mut self, system: impl IntoSystem<(), T, M>) -> T {
        let world = self.app.world_mut();
        world.run_system_once(system).expect("a system")
    }

    /// Name of the variant `host` shows.
    pub fn shown(&self, host: Entity) -> String {
        let root = get::<UiVariantHost>(&self.app, host).shown();
        get::<Name>(&self.app, root.expect("a variant")).to_string()
    }

    /// How many nodes there are of `name`.
    pub fn count(&mut self, name: &str) -> usize {
        let world = self.app.world_mut();
        let mut names = world.query::<&Name>();
        let names = names.iter(world);
        names.filter(|it| it.as_str() == name).count()
    }
}

pub fn variant(state: &str, children: Vec<UiNode>) -> UiNode {
    let mut root = frame(&format!("State={state}"), [0.0, 0.0, 200.0, 80.0]);
    root.children = children;
    root
}

/// An instance `name` of a set in `file` that the design file shows as `sample`.
pub fn host(name: &str, file: &str, sample: UiNode) -> UiNode {
    let mut host = frame(name, [100.0, 200.0, 200.0, 80.0]);
    host.node_kind = UiNodeKind::ComponentVariantHost;
    host.component_set_path = Some(file.into());
    host.children = vec![sample];
    host
}

pub fn set(name: &str, roots: Vec<UiNode>) -> UiTree {
    let mut root = frame(name, [0.0, 0.0, 200.0, 80.0]);
    root.node_kind = UiNodeKind::ComponentVariantHost;
    let mut set = component(root);
    set.kind = UiTreeKind::ComponentSet;
    let variants = roots.into_iter().map(|root| UiVariant {
        id: root.name.clone(),
        name: root.name.clone(),
        props: variant_props(&root.name),
        root,
    });
    set.variants = variants.collect();
    set
}
