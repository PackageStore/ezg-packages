//! Shadows of boxes. FigCraft shows none through what throws it.

use bevy::prelude::*;
use bevy::render::render_resource::{AsBindGroup, ShaderType};
use bevy::shader::ShaderRef;
use figcraft_bevy_schema::{BoxShadowSpec, CornerRadii, FillSpec, StrokeAlign, UiNode};

use crate::clip::outgrows_bevy;
use crate::color::{color, veil};
use crate::place::border;
use crate::shader::{self, add_shader};

/// A shadow on a node of its own, cut out where its box or the ring of its stroke is.
#[derive(Component, Debug, Clone, Copy)]
pub(crate) struct CutShadow {
    pub color: Color,
    radii: Vec4,
    thrown: Vec4,
    shape: Vec4,
}

#[derive(Asset, AsBindGroup, TypePath, Debug, Clone)]
pub(crate) struct ShadowMaterial {
    #[uniform(0)]
    uniform: ShadowUniform,
}

/// `Shadow` in `shadow.wgsl`.
#[derive(ShaderType, Debug, Clone, Copy)]
struct ShadowUniform {
    color: Vec4,
    radii: Vec4,
    thrown: Vec4,
    shape: Vec4,
}

impl From<&CutShadow> for ShadowMaterial {
    fn from(shadow: &CutShadow) -> Self {
        Self {
            uniform: ShadowUniform {
                color: shadow.color.to_linear().to_vec4(),
                radii: shadow.radii,
                thrown: shadow.thrown,
                shape: shadow.shape,
            },
        }
    }
}

impl UiMaterial for ShadowMaterial {
    fn fragment_shader() -> ShaderRef {
        shader::SHADOW.into()
    }
}

pub(crate) fn plugin(app: &mut App) {
    let source = concat!(
        include_str!("rounded_box.wgsl"),
        include_str!("shadow.wgsl")
    );
    add_shader(app, &shader::SHADOW, "shadow.wgsl", source);
    app.add_plugins(UiMaterialPlugin::<ShadowMaterial>::default());
}

/// Draws the shadows of `spec`. Returns the nodes that lie under its children.
///
/// `BoxShadow` shows through its box, and grows by a share of its size, so it serves the opaque box
/// that throws one of its own size and has corners that Bevy draws. It also serves a box that clips
/// what is in it, as it would clip the nodes of the others.
pub(crate) fn cast(
    commands: &mut Commands,
    entity: Entity,
    spec: &UiNode,
    opacity: f32,
) -> Vec<Entity> {
    let shadows = spec.shadows.iter();
    let outset = outset(spec);
    let is_as_large = shadows.clone().all(|it| it.spread + outset == 0.0);
    let is_bevys = is_as_large && opacity == 1.0 && is_filled(spec) && !outgrows_bevy(spec);
    if !spec.clip_children && !is_bevys {
        let layers = shadows.map(|shadow| commands.spawn(cut(spec, shadow, outset, opacity)).id());
        return layers.collect();
    }
    let styles = shadows.map(|shadow| ShadowStyle {
        color: ink(shadow, opacity),
        x_offset: px(shadow.offset[0]),
        y_offset: px(shadow.offset[1]),
        // Bevy adds it once, for both sides, and blurs by the deviation.
        spread_radius: px(2.0 * (shadow.spread + outset)),
        blur_radius: px(0.5 * shadow.blur),
    });
    let styles: Vec<_> = styles.collect();
    if !styles.is_empty() {
        commands.entity(entity).insert(BoxShadow(styles));
    }
    Vec::new()
}

fn ink(shadow: &BoxShadowSpec, opacity: f32) -> Color {
    let ink = if shadow.linear_veil_ink { veil } else { color };
    ink(shadow.color_srgb, opacity)
}

/// How far the stroke reaches out of the box.
fn outset(spec: &UiNode) -> f32 {
    let Some(stroke) = spec.stroke else {
        return 0.0;
    };
    match stroke.align {
        StrokeAlign::Inside => 0.0,
        StrokeAlign::Center => 0.5 * stroke.weight,
        StrokeAlign::Outside => stroke.weight,
    }
}

/// Whether nothing shows through the box.
fn is_filled(spec: &UiNode) -> bool {
    spec.fills.iter().any(|fill| match fill {
        FillSpec::Solid { srgb, .. } => srgb[3] >= 1.0,
        FillSpec::LinearGradient { stops, .. } => stops.iter().all(|stop| stop.srgb[3] >= 1.0),
        FillSpec::Image { .. } | FillSpec::NineSlice { .. } | FillSpec::Arc { .. } => false,
    })
}

/// The border of the node tells the shader how many pixels a design unit takes.
fn cut(spec: &UiNode, shadow: &BoxShadowSpec, outset: f32, opacity: f32) -> impl Bundle + use<> {
    let sigma = 0.5 * shadow.blur;
    let offset = Vec2::from(shadow.offset);
    let reach = shadow.spread.max(0.0) + 3.0 * sigma + offset.abs().max_element() + 1.0;
    let edge = px(-(border(spec) + outset + reach));
    let node = Node {
        position_type: PositionType::Absolute,
        left: edge,
        right: edge,
        top: edge,
        bottom: edge,
        border: px(reach).into(),
        ..default()
    };
    let ring = match spec.stroke {
        Some(stroke) if spec.fills.is_empty() => stroke.weight,
        _ => 0.0,
    };
    let shadow = CutShadow {
        color: ink(shadow, opacity),
        radii: grown(spec.radii, outset),
        thrown: offset.extend(sigma).extend(shadow.spread),
        shape: Vec4::new(reach, ring, 0.0, 0.0),
    };
    (node, shadow, Pickable::IGNORE)
}

fn grown(radii: CornerRadii, by: f32) -> Vec4 {
    let radii: [f32; 4] = radii.into();
    Vec4::from(radii.map(|radius| if radius > 0.0 { radius + by } else { 0.0 }))
}

type Material = MaterialNode<ShadowMaterial>;

pub(crate) fn write_materials(
    mut commands: Commands,
    mut materials: ResMut<Assets<ShadowMaterial>>,
    changed: Query<(Entity, &CutShadow, Option<&Material>), Changed<CutShadow>>,
) {
    for (entity, shadow, node) in &changed {
        let new = ShadowMaterial::from(shadow);
        if let Some(mut material) = node.and_then(|node| materials.get_mut(&node.0)) {
            *material = new;
            continue;
        }
        let node = MaterialNode(materials.add(new));
        commands.entity(entity).insert(node);
    }
}
