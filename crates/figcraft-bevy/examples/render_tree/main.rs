//! Draws an exported `*.ui.json` on the GPU without a window and saves the picture.
//!
//! ```text
//! cargo run --release -p figcraft-bevy --example render_tree -- \
//!     assets layout/screen-lobby.ui.json lobby.png [--state State=Cooldown] [--scale 2] \
//!     [--fonts folder] [--background 1a2030]
//! ```
//!
//! A screen gets the size of its design frame, a component its own.

mod fonts;
mod offscreen;

use std::env;
use std::fs;
use std::path::PathBuf;

use bevy::asset::RecursiveDependencyLoadState;
use bevy::prelude::*;
use figcraft_bevy::schema::{UiNode, UiTree};
use figcraft_bevy::{UiTreeAsset, UiVariantState, spawn_ui_tree};
use offscreen::Offscreen;

const USAGE: &str = "render_tree <ASSETS> <TREE.ui.json, inside ASSETS> <OUT.png> \
    [--state <VARIANT>] [--scale <N>] [--fonts <FOLDER>] [--background <RRGGBB>]";

struct Args {
    assets: PathBuf,
    tree: String,
    out: PathBuf,
    /// Name of a variant as the design file has it: `State=Cooldown`.
    state: Option<String>,
    scale: f32,
    fonts: Option<PathBuf>,
    background: Color,
}

fn main() -> Result<()> {
    let args = Args::read(env::args().skip(1))?;
    let assets = args.assets.canonicalize()?;
    let tree: UiTree = serde_json::from_slice(&fs::read(assets.join(&args.tree))?)?;
    let root = shown_root(&tree, args.state.as_deref())?;
    let rect = root.layout.rect();
    let design = Vec2::new(rect.width, rect.height);
    let size = (design * args.scale).round().as_uvec2();

    let mut stage = Offscreen::new(&assets, size, design, args.background);
    let _fonts = fonts::load(stage.world(), &tree, args.fonts.as_deref())?;
    let handle = load(&mut stage, &args.tree)?;
    spawn(&mut stage, &handle, args.state)?;
    let picture = stage.capture()?.try_into_dynamic()?;
    picture.to_rgb8().save(&args.out)?;
    println!("{}: {} x {}", args.out.display(), size.x, size.y);
    Ok(())
}

/// The variant named `state`, or else the tree itself.
fn shown_root<'a>(tree: &'a UiTree, state: Option<&str>) -> Result<&'a UiNode> {
    let Some(state) = state else {
        return Ok(tree
            .variants
            .first()
            .map_or(&tree.root, |first| &first.root));
    };
    let variant = tree.variants.iter().find(|variant| variant.name == state);
    let names = || {
        let names: Vec<_> = tree.variants.iter().map(|it| it.name.as_str()).collect();
        format!("no variant `{state}`, there is {names:?}")
    };
    Ok(&variant.ok_or_else(names)?.root)
}

fn load(stage: &mut Offscreen, path: &str) -> Result<Handle<UiTreeAsset>> {
    let handle: Handle<UiTreeAsset> = stage
        .world()
        .resource::<AssetServer>()
        .load(path.to_owned());
    stage.wait_for("the tree and its pictures", |stage| {
        let server = stage.world().resource::<AssetServer>();
        match server.recursive_dependency_load_state(&handle) {
            RecursiveDependencyLoadState::Loaded => Ok(Some(())),
            RecursiveDependencyLoadState::Failed(error) => Err(error.to_string().into()),
            _ => Ok(None),
        }
    })?;
    Ok(handle)
}

fn spawn(stage: &mut Offscreen, tree: &Handle<UiTreeAsset>, state: Option<String>) -> Result<()> {
    let world = stage.world();
    let trees = world.resource::<Assets<UiTreeAsset>>();
    let asset = trees.get(tree).ok_or("the tree is gone")?.clone();
    let root = spawn_ui_tree(&mut world.commands(), &asset).root;
    world.flush();
    if let Some(state) = state {
        world.entity_mut(root).insert(UiVariantState::from(state));
    }
    Ok(())
}

impl Args {
    fn read(mut words: impl Iterator<Item = String>) -> Result<Self> {
        let mut places = Vec::new();
        let (mut state, mut scale, mut fonts) = (None, 1.0, None);
        let mut background = Color::BLACK;
        while let Some(word) = words.next() {
            let Some(flag) = word.strip_prefix("--") else {
                places.push(word);
                continue;
            };
            let value = words.next().ok_or(USAGE)?;
            match flag {
                "state" => state = Some(value),
                "scale" => scale = value.parse()?,
                "fonts" => fonts = Some(value.into()),
                "background" => background = Srgba::hex(value)?.into(),
                _ => return Err(USAGE.into()),
            }
        }
        let [assets, tree, out] = <[String; 3]>::try_from(places).map_err(|_| USAGE)?;
        Ok(Self {
            assets: assets.into(),
            tree,
            out: out.into(),
            state,
            scale,
            fonts,
            background,
        })
    }
}
