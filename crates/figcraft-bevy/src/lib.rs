//! Shows the screens and components that `figcraft-bevy export` writes, one `bevy_ui` node for each
//! node of the design file. The game loads a [`UiTreeAsset`], calls [`spawn_ui_tree`] and attaches
//! clicks, states and live texts by the names of the nodes.

mod arc;
mod asset;
mod bind;
mod clip;
mod color;
mod dress;
mod filter;
mod flow;
mod gifts;
mod gradient;
mod hooks;
mod inner_shadow;
mod layer;
mod layer_pass;
mod line;
mod mipmap;
mod nodes;
mod opacity;
mod paint;
mod picture;
mod place;
mod preload;
mod scale;
mod shader;
mod shadow;
mod spawn;
mod stroke;
mod text;
mod trail;
mod untyped;
mod variant;

use bevy::app::PropagateSet;
use bevy::asset::AssetEventSystems;
use bevy::camera::CameraUpdateSystems;
use bevy::prelude::*;
use bevy::text::{detect_text_needs_rerender, load_font_assets_into_font_collection};
use bevy::ui::widget::{measure_text_system, text_system};
use bevy::ui::{ComputedUiRenderTargetInfo, UiSystems};

pub use arc::UiArc;
pub use asset::{UiManifestAsset, UiManifestSettings, UiTreeAsset};
pub use bind::{SpawnedUi, UiBind};
pub use color::icon_tint;
pub use dress::UiDress;
pub use figcraft_bevy_schema as schema;
pub use filter::{Filtered, UiImageFilter, UiImageFilterMaterial};
pub use opacity::UiOpacity;
pub use picture::{UiPictureFit, UiPictures};
pub use preload::{UiPreloadHandles, UiPreloadProgress};
pub use scale::{DesignFrame, fit_design_scale};
pub use spawn::{
    spawn_ui_overlay, spawn_ui_overlay_layers, spawn_ui_overlay_layers_with, spawn_ui_overlay_with,
    spawn_ui_subtree, spawn_ui_subtree_with, spawn_ui_tree, spawn_ui_tree_with,
};
pub use text::UiText;
pub use variant::{UiVariantHost, UiVariantState};

/// Loads exports and keeps spawned trees up to date. Add it after `DefaultPlugins`.
pub struct FigCraftUiPlugin {
    /// Frame that `UiScale` fits to the window. `None` leaves `UiScale` to the game.
    pub design_frame: Option<Vec2>,
}

impl Default for FigCraftUiPlugin {
    fn default() -> Self {
        Self {
            design_frame: Some(schema::DESIGN_FRAME.into()),
        }
    }
}

impl Plugin for FigCraftUiPlugin {
    fn build(&self, app: &mut App) {
        app.init_asset::<UiTreeAsset>()
            .init_asset::<UiManifestAsset>()
            .init_asset_loader::<asset::UiTreeLoader>()
            .init_asset_loader::<asset::UiManifestLoader>()
            .init_asset::<untyped::UntypedUiAsset>()
            .init_asset_loader::<untyped::UntypedUiLoader>()
            .init_resource::<text::LetterSheets>()
            .add_plugins((
                arc::plugin,
                filter::plugin,
                shadow::plugin,
                inner_shadow::plugin,
                stroke::plugin,
                layer::plugin,
                layer_pass::plugin,
            ))
            .add_systems(
                PostUpdate,
                (
                    (
                        variant::show_variants,
                        text::write_texts,
                        filter::swap_pictures,
                        (picture::contain, opacity::fade),
                    )
                        .chain()
                        .before(UiSystems::Prepare)
                        // Bevy itself orders this set with none of the others.
                        .before(UiSystems::Stack),
                    (
                        picture::cut,
                        clip::measure,
                        mipmap::give_levels,
                        arc::write_materials,
                        filter::write_materials,
                        shadow::write_materials,
                        inner_shadow::write_materials,
                        (stroke::measure, stroke::write_materials).chain(),
                        (layer::measure, layer::write_materials).chain(),
                    )
                        .chain()
                        .after(UiSystems::Layout)
                        .before(AssetEventSystems),
                    stroke::unclip.after(UiSystems::PostLayout),
                    line::measure
                        .after(variant::show_variants)
                        .after(load_font_assets_into_font_collection)
                        .before(detect_text_needs_rerender),
                    line::set_baselines
                        .after(measure_text_system)
                        .before(UiSystems::Layout),
                    (text::set_letters, text::sharpen)
                        .chain()
                        .after(text_system)
                        .before(AssetEventSystems),
                    scale::correct_new_nodes
                        .after(UiSystems::Prepare)
                        .before(PropagateSet::<ComputedUiRenderTargetInfo>::default()),
                ),
            );
        if let Some(frame) = self.design_frame {
            app.insert_resource(DesignFrame(frame)).add_systems(
                PostUpdate,
                fit_design_scale
                    .after(CameraUpdateSystems)
                    .before(UiSystems::Prepare)
                    .before(line::measure),
            );
        }
    }
}
