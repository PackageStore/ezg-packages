//! Strokes in a linear gradient: a shader draws them. Where two stops of Bevy's own gradient meet in
//! the middle of a row of pixels, it draws the row twice, which a stroke that is not opaque shows. Its
//! border is also a number of whole pixels, and no round box cuts it.

use std::array;

use bevy::prelude::*;
use bevy::render::render_resource::{AsBindGroup, ShaderType};
use bevy::shader::ShaderRef;
use bevy::ui::{CalculatedClip, ComputedNode, UiGlobalTransform};
use figcraft_bevy_schema::{GradientStop, StrokeSpec};

use crate::clip::{ClipShape, RoundClip};
use crate::color::ground_of;
use crate::gradient::{Gradient, GradientUniform};
use crate::shader::{self, add_shader};

/// Room for the soft edge of a stroke that stands out of its box, in design units.
const SOFT_EDGE: f32 = 2.0;

/// The stroke of the box `of`, on the box itself or on a node that lies over it.
#[derive(Component, Debug, Clone)]
pub(crate) struct GradientStroke {
    of: Entity,
    pub gradient: Gradient,
    /// How far it reaches out of the box and into it, in design units.
    reach: Vec2,
    /// Brightness of what lies under it, where its density is exact.
    ground: f32,
    /// The box as the node of the stroke sees it, and the pixels of a design unit.
    measured: (ClipShape, f32),
}

impl GradientStroke {
    pub fn new(
        of: Entity,
        spec: &StrokeSpec,
        run: [Vec2; 2],
        stops: &[GradientStop],
        opacity: f32,
    ) -> Self {
        let outset = spec.outset();
        Self {
            of,
            gradient: Gradient::new(run, stops, opacity),
            reach: Vec2::new(outset, spec.weight - outset),
            ground: ground_of(mean(stops)),
            measured: default(),
        }
    }
}

/// The colour in the middle of all that `stops` show.
fn mean(stops: &[GradientStop]) -> [f32; 4] {
    let count = stops.len().max(1) as f32;
    array::from_fn(|channel| stops.iter().map(|stop| stop.srgb[channel]).sum::<f32>() / count)
}

/// How far the node of `stroke` stands out of its box. Bevy draws the others as an outline, which
/// needs no room.
pub(crate) fn room(stroke: &StrokeSpec) -> f32 {
    if !stroke.is_gradient() || stroke.outset() == 0.0 {
        return 0.0;
    }
    stroke.outset() + SOFT_EDGE
}

#[derive(Asset, AsBindGroup, TypePath, Debug, Clone)]
pub(crate) struct StrokeMaterial {
    #[uniform(0)]
    stroke: StrokeUniform,
    #[uniform(1)]
    gradient: GradientUniform,
}

/// `Stroke` in `stroke.wgsl`.
#[derive(ShaderType, Debug, Clone, Copy)]
struct StrokeUniform {
    outline: ClipShape,
    clip: ClipShape,
    shape: Vec4,
}

impl StrokeMaterial {
    fn new(stroke: &GradientStroke, clip: ClipShape) -> Self {
        let (outline, unit) = stroke.measured;
        let reach = stroke.reach * unit;
        Self {
            stroke: StrokeUniform {
                outline,
                clip,
                shape: reach.extend(stroke.ground).extend(0.0),
            },
            gradient: GradientUniform::from(&stroke.gradient),
        }
    }
}

impl UiMaterial for StrokeMaterial {
    fn fragment_shader() -> ShaderRef {
        shader::STROKE.into()
    }
}

pub(crate) fn plugin(app: &mut App) {
    let source = concat!(
        include_str!("rounded_box.wgsl"),
        include_str!("gradient.wgsl"),
        include_str!("stroke.wgsl")
    );
    add_shader(app, &shader::STROKE, "stroke.wgsl", source);
    app.add_plugins(UiMaterialPlugin::<StrokeMaterial>::default());
}

/// Runs after the layout, which places the box and the stroke.
pub(crate) fn measure(
    mut strokes: Query<(&mut GradientStroke, &UiGlobalTransform)>,
    boxes: Query<(&Node, &ComputedNode, &UiGlobalTransform)>,
) {
    for (mut stroke, at) in &mut strokes {
        let Ok((node, computed, box_at)) = boxes.get(stroke.of) else {
            continue;
        };
        let Some(outline) = ClipShape::seen_from(at, (node, computed, box_at)) else {
            continue;
        };
        let measured = (outline, computed.inverse_scale_factor().recip());
        if stroke.measured != measured {
            stroke.measured = measured;
        }
    }
}

/// Bevy cuts a stroke that stands out of a box as one of the things in it.
pub(crate) fn unclip(
    mut strokes: Query<(&GradientStroke, &mut CalculatedClip)>,
    boxes: Query<Option<&CalculatedClip>, Without<GradientStroke>>,
) {
    for (stroke, mut clip) in &mut strokes {
        if let Ok(of_box) = boxes.get(stroke.of) {
            clip.set_if_neq(of_box.cloned().unwrap_or_default());
        }
    }
}

type Material = MaterialNode<StrokeMaterial>;
type Look = (
    Entity,
    &'static GradientStroke,
    Option<&'static RoundClip>,
    Option<&'static Material>,
);
type LookChanged = Or<(Changed<GradientStroke>, Changed<RoundClip>)>;

pub(crate) fn write_materials(
    mut commands: Commands,
    mut materials: ResMut<Assets<StrokeMaterial>>,
    changed: Query<Look, LookChanged>,
) {
    for (entity, stroke, clip, node) in &changed {
        let clip = clip.map(|clip| clip.shape).unwrap_or_default();
        let new = StrokeMaterial::new(stroke, clip);
        if let Some(mut material) = node.and_then(|node| materials.get_mut(&node.0)) {
            *material = new;
            continue;
        }
        let node = MaterialNode(materials.add(new));
        commands.entity(entity).insert(node);
    }
}
