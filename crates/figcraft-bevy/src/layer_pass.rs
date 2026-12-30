//! Draws every [`Layer`] in its picture, before the cameras draw the rest. A layer is a view of its
//! own: what is in it goes from the view of the camera to that one, and keeps its place on the screen.

use bevy::math::{Affine2, proj};
use bevy::prelude::*;
use bevy::render::render_asset::RenderAssets;
use bevy::render::render_phase::ViewSortedRenderPhases;
use bevy::render::render_resource::{
    LoadOp, Operations, RenderPassColorAttachment, RenderPassDescriptor, StoreOp,
};
use bevy::render::renderer::{RenderContext, RenderGraph, RenderGraphSystems};
use bevy::render::sync_world::{MainEntity, MainEntityHashMap, RenderEntity};
use bevy::render::texture::GpuImage;
use bevy::render::view::{ExtractedView, RetainedViewEntity};
use bevy::render::{Extract, ExtractSchedule, Render, RenderApp, RenderSystems};
use bevy::ui_render::{ExtractedUiMaterialNodes, RenderUiSystems, TransparentUi, UiViewTarget};

use crate::layer::{Layer, LayerMaterial};

type Phases = ViewSortedRenderPhases<TransparentUi>;

/// Depth of the view, as Bevy's own views of the UI have it.
const FAR: f32 = 1000.0;

struct LayerView {
    group: MainEntity,
    /// The entity of the view.
    view: Entity,
    phase: RetainedViewEntity,
    layer: Layer,
}

/// The layers that show, the outer ones first.
#[derive(Resource, Default)]
struct LayerViews(Vec<LayerView>);

pub(crate) fn plugin(app: &mut App) {
    let Some(render) = app.get_sub_app_mut(RenderApp) else {
        return;
    };
    render
        .init_resource::<LayerViews>()
        .add_systems(
            ExtractSchedule,
            extract.after(RenderUiSystems::ExtractCameraViews),
        )
        .add_systems(
            Render,
            (place, collect)
                .after(RenderSystems::Queue)
                .before(RenderSystems::PhaseSort),
        )
        .add_systems(
            RenderGraph,
            draw.after(RenderGraphSystems::Begin)
                .before(RenderGraphSystems::Render),
        );
}

fn extract(
    mut commands: Commands,
    layers: Extract<Query<(Entity, RenderEntity, &Layer)>>,
    mut views: ResMut<LayerViews>,
    mut phases: ResMut<Phases>,
) {
    views.0.clear();
    for (group, view, layer) in &layers {
        if layer.bounds.is_empty() {
            continue;
        }
        let group = MainEntity::from(group);
        let phase = RetainedViewEntity::new(group, None, 0);
        phases.prepare_for_new_frame(phase);
        commands.entity(view).insert(view_of(layer, phase));
        views.0.push(LayerView {
            group,
            view,
            phase,
            layer: layer.clone(),
        });
    }
    views.0.sort_by_key(|it| it.layer.depth);
}

/// Shows the pixels of the screen from the corner of the layer on.
fn view_of(layer: &Layer, retained_view_entity: RetainedViewEntity) -> ExtractedView {
    let from = layer.bounds.min;
    let to = from + layer.size().as_vec2();
    ExtractedView {
        retained_view_entity,
        clip_from_view: proj::orthographic(from.x, to.x, to.y, from.y, 0.0, FAR),
        world_from_view: GlobalTransform::from_xyz(0.0, 0.0, FAR - 0.1),
        clip_from_world: None,
        target_format: layer.format,
        viewport: UVec4::from((UVec2::ZERO, layer.size())),
        color_grading: default(),
        invert_culling: false,
    }
}

/// A group shows its picture where the picture was taken.
fn place(views: Res<LayerViews>, mut groups: ResMut<ExtractedUiMaterialNodes<LayerMaterial>>) {
    for LayerView { group, layer, .. } in &views.0 {
        let shown = groups.uinodes.get_mut(group);
        for node in shown.into_iter().flat_map(|(_, nodes)| nodes.values_mut()) {
            node.transform = Affine2::from_translation(layer.bounds.center());
            node.rect = Rect::from_corners(Vec2::ZERO, layer.bounds.size());
            node.border = default();
            node.border_radius = default();
        }
    }
}

/// Moves what is in a layer from the view of the camera to that of the layer.
fn collect(
    views: Res<LayerViews>,
    groups: Res<ExtractedUiMaterialNodes<LayerMaterial>>,
    cameras: Query<&ExtractedView, With<UiViewTarget>>,
    mut phases: ResMut<Phases>,
) {
    let mut layer_of = MainEntityHashMap::<usize>::default();
    let mut layer_around = MainEntityHashMap::<usize>::default();
    for (i, LayerView { group, layer, .. }) in views.0.iter().enumerate() {
        if let Some(outer) = layer_of.get(group) {
            layer_around.insert(*group, *outer);
        }
        layer_of.extend(layer.members.iter().map(|it| (MainEntity::from(*it), i)));
    }
    let is_picture = |view: Entity, group: &MainEntity| {
        let shown = groups.uinodes.get(group);
        shown.is_some_and(|(_, nodes)| nodes.contains_key(&view))
    };
    for camera in &cameras {
        let Some(phase) = phases.get_mut(&camera.retained_view_entity) else {
            continue;
        };
        let home = |(item, member): &(Entity, MainEntity)| {
            let layers = if is_picture(*item, member) {
                &layer_around
            } else {
                &layer_of
            };
            let layer = *layers.get(member)?;
            let fits = views.0[layer].layer.format == camera.target_format;
            if !fits {
                warn_once!(
                    "a camera draws in {:?}: its groups do not fade",
                    camera.target_format
                );
            }
            fits.then_some(((*item, *member), layer))
        };
        let moved: Vec<_> = phase.items.keys().filter_map(home).collect();
        let take = |(key, layer)| Some((phase.items.swap_remove(&key)?, layer));
        let moved: Vec<_> = moved.into_iter().filter_map(take).collect();
        for (item, layer) in moved {
            if let Some(phase) = phases.get_mut(&views.0[layer].phase) {
                phase.add_transient(item);
            }
        }
    }
}

/// The inner layers first: the outer ones show them.
fn draw(
    world: &World,
    views: Res<LayerViews>,
    phases: Res<Phases>,
    images: Res<RenderAssets<GpuImage>>,
    mut context: RenderContext,
) {
    for LayerView {
        view, phase, layer, ..
    } in views.0.iter().rev()
    {
        let (Some(phase), Some(picture)) = (phases.get(phase), images.get(&layer.picture)) else {
            continue;
        };
        let mut pass = context.begin_tracked_render_pass(RenderPassDescriptor {
            label: Some("figcraft_layer"),
            color_attachments: &[Some(RenderPassColorAttachment {
                view: &picture.texture_view,
                depth_slice: None,
                resolve_target: None,
                ops: Operations {
                    load: LoadOp::Clear(default()),
                    store: StoreOp::Store,
                },
            })],
            depth_stencil_attachment: None,
            timestamp_writes: None,
            occlusion_query_set: None,
            multiview_mask: None,
        });
        if let Err(error) = phase.render(&mut pass, world, *view) {
            error!("a layer: {error:?}");
        }
    }
}
