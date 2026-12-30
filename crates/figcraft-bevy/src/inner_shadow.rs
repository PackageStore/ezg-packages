//! Shadows in boxes. FigCraft mixes them with the fill in encoded values and Bevy in linear light, so
//! the shader takes the fill into account that lies under them.

use bevy::log::warn;
use bevy::prelude::*;
use bevy::render::render_resource::{AsBindGroup, ShaderType};
use bevy::shader::ShaderRef;
use bevy::ui::ComputedNode;
use figcraft_bevy_schema::{FillSpec, GradientStop, InnerShadowSpec, UiNode};

use crate::clip::{ClipShape, RoundClip};
use crate::color::{LIGHT, color};
use crate::gradient::{Gradient, GradientUniform};
use crate::shader::{self, add_shader};

/// Length of `each` in `inner_shadow.wgsl`.
const MOST_SHADOWS: usize = 8;

/// All the shadows in a box, on the box itself or on a node that lies over its fills. It needs a
/// `RoundClip`, which knows the corners.
#[derive(Component, Debug, Clone)]
pub(crate) struct InnerShadows {
    /// Bottom first.
    pub shadows: Vec<InnerShadow>,
    /// What the box shows under them.
    ground: Gradient,
}

#[derive(Debug, Clone, Copy)]
pub(crate) struct InnerShadow {
    pub color: Color,
    /// Way to the right and down, standard deviation of the blur, spread. In design units.
    way: Vec4,
}

impl InnerShadows {
    pub fn new(spec: &UiNode, opacity: f32) -> Self {
        let all = &spec.inner_shadows;
        if all.len() > MOST_SHADOWS {
            warn!(
                "{} shows the first {MOST_SHADOWS} shadows in it, not all {}",
                spec.name,
                all.len()
            );
        }
        let shadows = all.iter().take(MOST_SHADOWS);
        Self {
            shadows: shadows
                .map(|shadow| InnerShadow::new(shadow, opacity))
                .collect(),
            ground: ground(&spec.fills),
        }
    }
}

impl InnerShadow {
    fn new(spec: &InnerShadowSpec, opacity: f32) -> Self {
        let [x, y] = spec.offset;
        Self {
            color: color(spec.color_srgb, opacity),
            way: Vec4::new(x, y, 0.5 * spec.blur, spec.spread),
        }
    }
}

/// What the top one of `fills` shows. Nobody knows the colours of a picture or of what is behind the
/// box, so these count as a light grey.
fn ground(fills: &[FillSpec]) -> Gradient {
    let over_grey = |[r, g, b, a]: [f32; 4]| {
        let [r, g, b] = [r, g, b].map(|ink| LIGHT + (ink - LIGHT) * a);
        [r, g, b, 1.0]
    };
    match fills.last() {
        Some(FillSpec::Solid { srgb, .. }) => Gradient::plain(color(over_grey(*srgb), 1.0)),
        Some(FillSpec::LinearGradient { from, to, stops }) => {
            let stops = stops.iter().map(|stop| GradientStop {
                srgb: over_grey(stop.srgb),
                ..*stop
            });
            let run = [*from, *to].map(Vec2::from);
            Gradient::new(run, &stops.collect::<Vec<_>>(), 1.0)
        }
        _ => Gradient::plain(color([LIGHT, LIGHT, LIGHT, 1.0], 1.0)),
    }
}

#[derive(Asset, AsBindGroup, TypePath, Debug, Clone)]
pub(crate) struct InnerShadowMaterial {
    #[uniform(0)]
    shadows: ShadowsUniform,
    #[uniform(1)]
    ground: GradientUniform,
}

/// `Shadows` in `inner_shadow.wgsl`.
#[derive(ShaderType, Debug, Clone, Copy)]
struct ShadowsUniform {
    clip: ClipShape,
    shape: Vec4,
    each: [Throw; MOST_SHADOWS],
}

#[derive(ShaderType, Debug, Clone, Copy, Default)]
struct Throw {
    color: Vec4,
    way: Vec4,
}

impl InnerShadowMaterial {
    fn new(inner: &InnerShadows, clip: ClipShape, unit: f32) -> Self {
        let mut each = [Throw::default(); MOST_SHADOWS];
        for (throw, shadow) in each.iter_mut().zip(&inner.shadows) {
            throw.color = shadow.color.to_srgba().to_vec4();
            throw.way = shadow.way;
        }
        let count = inner.shadows.len() as f32;
        Self {
            shadows: ShadowsUniform {
                clip,
                shape: Vec4::new(unit, count, 0.0, 0.0),
                each,
            },
            ground: GradientUniform::from(&inner.ground),
        }
    }
}

impl UiMaterial for InnerShadowMaterial {
    fn fragment_shader() -> ShaderRef {
        shader::INNER_SHADOW.into()
    }
}

pub(crate) fn plugin(app: &mut App) {
    let source = concat!(
        include_str!("rounded_box.wgsl"),
        include_str!("soft_box.wgsl"),
        include_str!("gradient.wgsl"),
        include_str!("inner_shadow.wgsl")
    );
    add_shader(app, &shader::INNER_SHADOW, "inner_shadow.wgsl", source);
    app.add_plugins(UiMaterialPlugin::<InnerShadowMaterial>::default());
}

type Material = MaterialNode<InnerShadowMaterial>;
type Look = (
    Entity,
    &'static InnerShadows,
    &'static RoundClip,
    &'static ComputedNode,
    Option<&'static Material>,
);
type LookChanged = Or<(Changed<InnerShadows>, Changed<RoundClip>)>;

/// Runs after the clips are measured. Another scale of the UI gives a box another size in pixels, which
/// changes its clip.
pub(crate) fn write_materials(
    mut commands: Commands,
    mut materials: ResMut<Assets<InnerShadowMaterial>>,
    changed: Query<Look, LookChanged>,
) {
    for (entity, inner, clip, computed, node) in &changed {
        let unit = computed.inverse_scale_factor().recip();
        let new = InnerShadowMaterial::new(inner, clip.shape, unit);
        if let Some(mut material) = node.and_then(|node| materials.get_mut(&node.0)) {
            *material = new;
            continue;
        }
        let node = MaterialNode(materials.add(new));
        commands.entity(entity).insert(node);
    }
}
