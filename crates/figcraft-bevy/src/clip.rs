//! Boxes that clip with round corners. Bevy cuts what is in them along their straight edges, so the
//! shader of a picture takes the corners off. It also draws the corners that Bevy would make smaller.

use std::array;

use bevy::math::Affine2;
use bevy::prelude::*;
use bevy::render::render_resource::ShaderType;
use bevy::ui::{ComputedNode, UiGlobalTransform};
use figcraft_bevy_schema::{CornerRadii, UiNode};

/// Steps of a pixel in which a picture moves in its box: a finer one is noise of the numbers, and
/// every change costs a new material.
const STEPS: f32 = 64.0;

/// How much smaller, in design units, Bevy may draw a corner before a material draws it instead.
const UNSEEN: f32 = 1.0;

/// Whether `spec` has a corner that Bevy would not draw: it cuts each to half of the short side.
pub(crate) fn outgrows_bevy(spec: &UiNode) -> bool {
    let rect = spec.layout.rect();
    let largest = 0.5 * rect.width.min(rect.height) + UNSEEN;
    let radii: [f32; 4] = spec.radii.into();
    radii.into_iter().any(|radius| radius > largest)
}

/// Cuts the picture of its node to its own corners and to those of `by`, a box above it or the node
/// itself.
///
/// A picture that stretches takes it, a plain colour, which is drawn as one, an arc, a stroke in a
/// gradient and the shadows in a box. All others keep the corners that stick out: texts, strokes of one colour, fills in a
/// gradient and sliced or tiled pictures.
#[derive(Component, Debug, Clone, Copy, PartialEq)]
pub(crate) struct RoundClip {
    by: Entity,
    pub shape: ClipShape,
}

impl RoundClip {
    pub fn new(by: Entity) -> Self {
        Self {
            by,
            shape: ClipShape::default(),
        }
    }
}

/// `Clip` in `rounded_box.wgsl`. It clips nothing as long as its box has no size.
#[derive(ShaderType, Debug, Clone, Copy, Default, PartialEq)]
pub(crate) struct ClipShape {
    own: Vec4,
    turn: Vec4,
    place: Vec4,
    radii: Vec4,
}

impl ClipShape {
    /// The box of `clip` as a node at `at` sees it: from the middle of the one to that of the other.
    pub fn seen_from(
        at: &UiGlobalTransform,
        (node, clip, clip_at): (&Node, &ComputedNode, &UiGlobalTransform),
    ) -> Option<Self> {
        let Affine2 {
            matrix2,
            translation,
        } = clip_at.try_inverse()? * Affine2::from(*at);
        let place = (translation * STEPS).round() / STEPS;
        Some(Self {
            own: Vec4::ZERO,
            turn: Vec4::from((matrix2.x_axis, matrix2.y_axis)),
            place: Vec4::from((place, clip.size())),
            radii: drawn_radii(node, clip),
        })
    }
}

/// In pixels, as FigCraft draws them.
fn drawn_radii(node: &Node, computed: &ComputedNode) -> Vec4 {
    let BorderRadius {
        top_left,
        top_right,
        bottom_right,
        bottom_left,
    } = node.border_radius;
    let asked = [top_left, top_right, bottom_right, bottom_left];
    let [by_bevy, _]: [[f32; 4]; 2] = computed.border_radius().into();
    let radii = array::from_fn(|corner| match asked[corner].x {
        Val::Px(radius) => radius / computed.inverse_scale_factor(),
        _ => by_bevy[corner],
    });
    let fitted = CornerRadii::from(radii).fitted(computed.size().into());
    <[f32; 4]>::from(fitted).into()
}

/// Runs after the layout, which places both boxes.
pub(crate) fn measure(
    mut clipped: Query<(&mut RoundClip, &Node, &ComputedNode, &UiGlobalTransform)>,
    boxes: Query<(&Node, &ComputedNode, &UiGlobalTransform)>,
) {
    for (mut clip, node, computed, at) in &mut clipped {
        let by = clip.by;
        let Ok(clip_box) = boxes.get(by) else {
            continue;
        };
        let Some(seen) = ClipShape::seen_from(at, clip_box) else {
            continue;
        };
        let own = drawn_radii(node, computed);
        let shape = ClipShape { own, ..seen };
        clip.set_if_neq(RoundClip { by, shape });
    }
}
