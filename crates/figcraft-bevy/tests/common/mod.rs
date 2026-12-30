//! An app with the plugins of a game but no GPU and no window on the screen.
#![allow(dead_code, reason = "every test file uses its own part")]

pub mod sets;

use std::path::{Path, PathBuf};

use bevy::asset::AssetApp;
use bevy::asset::io::embedded::EmbeddedAssetRegistry;
use bevy::asset::io::memory::{Dir, MemoryAssetReader};
use bevy::asset::io::{AssetSourceBuilder, AssetSourceId};
use bevy::log::LogPlugin;
use bevy::prelude::*;
use bevy::render::RenderPlugin;
use bevy::render::settings::{RenderCreation, WgpuSettings};
use bevy::window::WindowResolution;
use figcraft_bevy::schema::{Rect, *};
use figcraft_bevy::{FigCraftUiPlugin, SpawnedUi, UiTreeAsset, spawn_ui_tree};

pub const RED: [f32; 4] = [1.0, 0.0, 0.0, 1.0];
pub const INK: [f32; 4] = [0.1, 0.1, 0.2, 1.0];

/// A PNG of 1 × 1.
pub const PNG: &[u8] = &[
    137, 80, 78, 71, 13, 10, 26, 10, 0, 0, 0, 13, 73, 72, 68, 82, 0, 0, 0, 1, 0, 0, 0, 1, 8, 6, 0,
    0, 0, 31, 21, 196, 137, 0, 0, 0, 13, 73, 68, 65, 84, 120, 156, 99, 248, 207, 192, 240, 31, 0,
    5, 0, 1, 255, 137, 153, 61, 29, 0, 0, 0, 0, 73, 69, 78, 68, 174, 66, 96, 130,
];

pub fn app(width: u32, height: u32) -> App {
    app_at([width, height], 1)
}

/// A window of `size` logical pixels, each `density` physical ones wide.
pub fn app_at(size: [u32; 2], density: u32) -> App {
    let mut app = App::new();
    finish(&mut app, size, density, FigCraftUiPlugin::default());
    app
}

/// A window of the design frame whose `UiScale` the game sets.
pub fn app_with_own_scale() -> App {
    let mut app = App::new();
    let plugin = FigCraftUiPlugin { design_frame: None };
    finish(&mut app, [1080, 2400], 1, plugin);
    app
}

/// An app whose asset folder is in memory.
pub fn app_with_files(files: Vec<(&str, Vec<u8>)>) -> App {
    let dir = Dir::default();
    for (path, bytes) in files {
        dir.insert_asset(Path::new(path), bytes);
    }
    let mut app = App::new();
    let reader = move || Box::new(MemoryAssetReader { root: dir.clone() }) as _;
    app.register_asset_source(AssetSourceId::Default, AssetSourceBuilder::new(reader));
    finish(&mut app, [1080, 2400], 1, FigCraftUiPlugin::default());
    app
}

/// Puts a file at `embedded://<path>`, also after the start of the app.
pub fn embed(app: &App, path: &str, bytes: Vec<u8>) {
    let files = app.world().resource::<EmbeddedAssetRegistry>();
    files.insert_asset(PathBuf::new(), Path::new(path), bytes);
}

pub fn json(tree: &UiTree) -> Vec<u8> {
    serde_json::to_vec(tree).expect("a tree")
}

/// Adds the plugins to an app that may have asset sources already.
fn finish(app: &mut App, size: [u32; 2], density: u32, plugin: FigCraftUiPlugin) {
    let [width, height] = size.map(|length| length * density);
    let window = Window {
        resolution: WindowResolution::new(width, height).with_scale_factor_override(density as f32),
        ..default()
    };
    let no_gpu = WgpuSettings {
        backends: None,
        ..default()
    };
    let plugins = DefaultPlugins
        .build()
        .disable::<LogPlugin>()
        .set(WindowPlugin {
            primary_window: Some(window),
            ..default()
        })
        .set(RenderPlugin {
            render_creation: RenderCreation::Automatic(Box::new(no_gpu)),
            ..default()
        });
    app.add_plugins((plugins, plugin));
    app.finish();
    app.cleanup();
    app.world_mut().spawn(Camera2d);
    app.update();
}

/// Spawns `tree` and lets the plugin and the layout run.
pub fn spawn(app: &mut App, tree: UiTree) -> SpawnedUi {
    spawn_with(app, tree, [])
}

/// `images` are the textures by their `asset_path`.
pub fn spawn_with<const N: usize>(
    app: &mut App,
    tree: UiTree,
    images: [(&str, Handle<Image>); N],
) -> SpawnedUi {
    let images = images.map(|(path, image)| (path.into(), image));
    let images = images.into_iter().collect();
    let asset = UiTreeAsset {
        tree,
        images,
        sets: default(),
    };
    let ui = spawn_ui_tree(&mut app.world_mut().commands(), &asset);
    app.update();
    ui
}

pub fn screen(children: Vec<UiNode>) -> UiTree {
    let mut root = frame("Screen", [0.0, 0.0, 1080.0, 2400.0]);
    root.children = children;
    tree(UiTreeKind::Screen, root)
}

pub fn component(root: UiNode) -> UiTree {
    tree(UiTreeKind::Component, root)
}

fn tree(kind: UiTreeKind, root: UiNode) -> UiTree {
    let rect = root.layout.rect();
    UiTree {
        id: "1:1".into(),
        name: root.name.clone(),
        kind,
        design_size: [rect.width, rect.height],
        root,
        variants: Vec::new(),
    }
}

/// A frame at `[x, y, width, height]`, held at its top left.
pub fn frame(name: &str, rect: [f32; 4]) -> UiNode {
    pinned(name, rect, Constraints::default())
}

pub fn pinned(name: &str, rect: [f32; 4], constraints: Constraints) -> UiNode {
    let layout = LayoutSpec::absolute(self::rect(rect), constraints);
    UiNode::new(name, name, UiNodeKind::Frame, layout)
}

pub fn rect([x, y, width, height]: [f32; 4]) -> Rect {
    Rect {
        x,
        y,
        width,
        height,
    }
}

pub fn solid(srgb: [f32; 4]) -> FillSpec {
    FillSpec::Solid {
        srgb,
        linear_veil_ink: false,
    }
}

pub fn image(path: &str, filters: ImageFilterSpec) -> FillSpec {
    FillSpec::Image {
        asset_path: path.into(),
        image_hash: "0".into(),
        scale_mode: ImageScaleMode::Crop,
        crop_transform: None,
        tile_scale: 1.0,
        tint_srgb: None,
        filters,
    }
}

pub fn text(name: &str, characters: &str) -> UiNode {
    let mut node = frame(name, [0.0, 0.0, 200.0, 40.0]);
    node.node_kind = UiNodeKind::Text;
    node.text = Some(TextSpec {
        characters: characters.into(),
        style: TextStyleToken {
            id: "S:1".into(),
            name: "Text/Label".into(),
            font_family: "Fira Mono".into(),
            font_style: "Bold".into(),
            font_size: 24.0,
            line_height: LineHeightSpec::Pixels(30.0),
            letter_spacing: LetterSpacingSpec::Percent(2.0),
            case: TextCase::Original,
            kern_enabled: true,
            outline: None,
            shadow: None,
        },
        align_h: TextAlignH::Center,
        align_v: TextAlignV::Middle,
        leading_trim: LeadingTrim::None,
        auto_resize: TextAutoResize::None,
        color_srgb: [1.0; 4],
        outline: None,
    });
    node
}

pub fn bound(mut node: UiNode, bind_id: &str) -> UiNode {
    node.bind = Some(BindSpec {
        bind_id: Some(bind_id.into()),
        ..default()
    });
    node
}

pub fn get<T: Component>(app: &App, entity: Entity) -> &T {
    let found = app.world().get::<T>(entity);
    found.unwrap_or_else(|| panic!("no {}", std::any::type_name::<T>()))
}

/// Where a node ended up on the window, in whole pixels: `[left, top, width, height]`.
pub fn place(app: &App, entity: Entity) -> [f32; 4] {
    exact_place(app, entity).map(f32::round)
}

pub fn exact_place(app: &App, entity: Entity) -> [f32; 4] {
    let size = get::<ComputedNode>(app, entity).size();
    let middle = get::<UiGlobalTransform>(app, entity).translation;
    let corner = middle - size * 0.5;
    [corner.x, corner.y, size.x, size.y]
}
