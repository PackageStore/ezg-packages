//! Arcs and rings: a shader draws them, so a game can turn them.

use std::f32::consts::TAU;

use bevy::prelude::*;
use bevy::render::render_resource::{AsBindGroup, ShaderType};
use bevy::shader::ShaderRef;
use figcraft_bevy_schema::ArcSpec;

use crate::clip::{ClipShape, RoundClip};
use crate::shader::{self, add_shader};

/// A part of the ellipse that fills its node, or of a ring in it. A node has it where the design file
/// has an arc or a ring of one colour.
///
/// [`ArcSpec::set_turns`] shows a cooldown or a progress, with the hole and the colour of the design.
#[derive(Component, Debug, Clone, Copy, PartialEq, Deref, DerefMut)]
pub struct UiArc {
    #[deref]
    pub arc: ArcSpec,
    pub color: Color,
}

impl UiArc {
    /// A white one without a hole, see [`ArcSpec::set_turns`].
    pub fn from_turns(from: f32, to: f32) -> Self {
        let mut arc = ArcSpec::default();
        arc.set_turns(from, to);
        Self {
            arc,
            color: Color::WHITE,
        }
    }
}

#[derive(Asset, AsBindGroup, TypePath, Debug, Clone)]
pub(crate) struct ArcMaterial {
    #[uniform(0)]
    uniform: ArcUniform,
}

/// `Arc` in `arc.wgsl`.
#[derive(ShaderType, Debug, Clone, Copy)]
struct ArcUniform {
    color: Vec4,
    shape: Vec4,
    clip: ClipShape,
}

impl ArcMaterial {
    fn new(arc: &UiArc, clip: ClipShape) -> Self {
        // A share of nothing is no number: it shows nothing.
        let is_shown = arc.sweep > 0.0;
        let reach = if is_shown {
            0.5 * arc.sweep.min(TAU)
        } else {
            0.0
        };
        Self {
            uniform: ArcUniform {
                color: arc.color.to_linear().to_vec4(),
                shape: Vec4::new(arc.start + reach, reach, arc.inner_radius, 0.0),
                clip,
            },
        }
    }
}

impl UiMaterial for ArcMaterial {
    fn fragment_shader() -> ShaderRef {
        shader::ARC.into()
    }
}

pub(crate) fn plugin(app: &mut App) {
    let source = concat!(include_str!("rounded_box.wgsl"), include_str!("arc.wgsl"));
    add_shader(app, &shader::ARC, "arc.wgsl", source);
    app.add_plugins(UiMaterialPlugin::<ArcMaterial>::default());
}

type Material = MaterialNode<ArcMaterial>;
type Look = (
    Entity,
    &'static UiArc,
    Option<&'static RoundClip>,
    Option<&'static Material>,
);
type LookChanged = Or<(Changed<UiArc>, Changed<RoundClip>)>;

pub(crate) fn write_materials(
    mut commands: Commands,
    mut materials: ResMut<Assets<ArcMaterial>>,
    changed: Query<Look, LookChanged>,
) {
    for (entity, arc, clip, node) in &changed {
        let clip = clip.map(|clip| clip.shape).unwrap_or_default();
        let new = ArcMaterial::new(arc, clip);
        if let Some(mut material) = node.and_then(|node| materials.get_mut(&node.0)) {
            *material = new;
            continue;
        }
        let node = MaterialNode(materials.add(new));
        commands.entity(entity).insert(node);
    }
}
