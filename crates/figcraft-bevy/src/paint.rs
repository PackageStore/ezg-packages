//! Fills and strokes of a node.

use std::f32::consts::TAU;

use bevy::platform::collections::HashMap;
use bevy::prelude::*;
use bevy::ui::widget::NodeImageMode;
use bevy::ui::{
    BackgroundGradient, ColorStop, InterpolationColorSpace, LinearGradient, UiRect, VisualBox,
};
use figcraft_bevy_schema::{
    FillSpec, GradientStop, ImageFilterSpec, ImageScaleMode, StrokeAlign, StrokePaint, StrokeSpec,
    UiNode,
};

use crate::arc::UiArc;
use crate::clip::{RoundClip, outgrows_bevy};
use crate::color::{color, icon_tint, veil};
use crate::filter::UiImageFilter;
use crate::inner_shadow::InnerShadows;
use crate::picture::{UiPictureFit, UiPictureLayers, mode, picture, sliced};
use crate::place::{border, inside_stroke};
use crate::shadow::cast;
use crate::stroke::{GradientStroke, room};

const WHITE: [f32; 4] = [1.0; 4];

/// What a node takes from all that is above it.
#[derive(Debug, Clone, Copy)]
pub(crate) struct Above {
    pub opacity: f32,
    /// The nearest box that clips with round corners. Below none of them, a node with corners that
    /// Bevy would not draw is its own.
    pub clip: Option<Entity>,
}

/// Draws the shadows, the fills, the inner shadows and the stroke of `spec`. Returns the nodes that lie under its
/// children: Bevy draws the paints of one node in an order of its own, and below its children, so a
/// pile of them or what lies over a shadow takes a node each. `picture` is the one the game gave
/// instead of those of the file.
pub(crate) fn paint(
    commands: &mut Commands,
    entity: Entity,
    spec: &UiNode,
    above: Above,
    images: &HashMap<String, Handle<Image>>,
    picture: Option<Handle<Image>>,
) -> Vec<Entity> {
    let itself = outgrows_bevy(spec).then_some(entity);
    let above = Above {
        clip: above.clip.or(itself),
        ..above
    };
    let rect = spec.layout.rect();
    let size = Vec2::new(rect.width, rect.height);
    let brush = Brush {
        of: entity,
        size,
        tuck: tuck(spec, size, above.opacity),
        above,
        images,
        picture,
    };
    let mut layers = cast(commands, entity, spec, above.opacity);
    if layers.is_empty() && !is_pile(spec, above) {
        let mut entity = commands.entity(entity);
        if let Some(fill) = spec.fills.first() {
            brush.fill(&mut entity, fill);
            if is_picture(fill) {
                let layers = vec![entity.id()];
                entity.insert(UiPictureLayers(layers));
            }
        }
        if let Some(stroke) = &spec.stroke {
            brush.stroke(&mut entity, stroke);
        }
        brush.shade(&mut entity, spec);
        return layers;
    }
    let layer = layer_node(spec, 0.0);
    let mut pictures = Vec::new();
    for fill in &spec.fills {
        let node = Node {
            border: px(brush.tuck_of(fill)).into(),
            ..layer.clone()
        };
        let mut entity = commands.spawn((node, Pickable::IGNORE));
        brush.fill(&mut entity, fill);
        layers.push(entity.id());
        if is_picture(fill) {
            pictures.push(entity.id());
        }
    }
    if !pictures.is_empty() {
        commands.entity(entity).insert(UiPictureLayers(pictures));
    }
    if !spec.inner_shadows.is_empty() {
        let border = px(brush.tuck).into();
        let node = Node { border, ..layer };
        let mut entity = commands.spawn((node, Pickable::IGNORE));
        brush.shade(&mut entity, spec);
        layers.push(entity.id());
    }
    if let Some(stroke) = &spec.stroke {
        let node = Node {
            border: UiRect::all(px(inside_stroke(spec))),
            ..layer_node(spec, room(stroke))
        };
        let mut entity = commands.spawn((node, Pickable::IGNORE));
        brush.stroke(&mut entity, stroke);
        layers.push(entity.id());
    }
    layers
}

/// Whether `fill` shows a file. A plain colour that is clipped is a picture too, but of no file.
fn is_picture(fill: &FillSpec) -> bool {
    matches!(fill, FillSpec::Image { .. } | FillSpec::NineSlice { .. })
}

/// More than one node can draw in the right order: pictures and gradients cover its border, and a
/// picture that is not as large as its box needs one of its own. So does a stroke that takes no room,
/// where a border would, and one in a gradient that has a fill under it or stands out of the box. An
/// inner shadow lies under the stroke, and one node has no order for it and a picture.
fn is_pile(spec: &UiNode, above: Above) -> bool {
    let has_gradient =
        |it: &StrokeSpec| it.is_gradient() && (room(it) > 0.0 || !spec.fills.is_empty());
    if inside_stroke(spec) > border(spec) || spec.stroke.as_ref().is_some_and(has_gradient) {
        return true;
    }
    let is_shaded = !spec.inner_shadows.is_empty();
    if is_shaded && spec.stroke.is_some() {
        return true;
    }
    match spec.fills.as_slice() {
        [] => false,
        // One that is clipped is a picture.
        [FillSpec::Solid { .. }] if above.clip.is_none() => false,
        [FillSpec::Image { scale_mode, .. }] if *scale_mode == ImageScaleMode::Fit => true,
        [FillSpec::LinearGradient { .. }] => spec.stroke.is_some(),
        [_] => is_shaded || spec.stroke.is_some(),
        _ => true,
    }
}

/// How far a fill in a node of its own stays inside the edge of its box: up to the middle of the
/// stroke that hides it. Where both end at one edge, the fill shows through the pixels that the stroke
/// covers in part. Under a stroke that is not opaque it shows as far as it reaches.
fn tuck(spec: &UiNode, size: Vec2, opacity: f32) -> f32 {
    match &spec.stroke {
        Some(stroke) if stroke.is_opaque(opacity) => {
            0.5 * inside_stroke(spec).min(size.min_element())
        }
        _ => 0.0,
    }
}

/// Covers the border of its parent too, and `room` around it.
fn layer_node(spec: &UiNode, room: f32) -> Node {
    let edge = px(-(border(spec) + room));
    Node {
        position_type: PositionType::Absolute,
        left: edge,
        right: edge,
        top: edge,
        bottom: edge,
        margin: auto().into(),
        border_radius: radius(spec),
        ..default()
    }
}

pub(crate) fn radius(spec: &UiNode) -> BorderRadius {
    let radii = spec.radii;
    BorderRadius::px(
        radii.top_left,
        radii.top_right,
        radii.bottom_right,
        radii.bottom_left,
    )
}

struct Brush<'a> {
    /// The box that it paints.
    of: Entity,
    size: Vec2,
    /// Width of the empty border that keeps a fill under the stroke. The fill keeps its place.
    tuck: f32,
    above: Above,
    images: &'a HashMap<String, Handle<Image>>,
    /// Instead of all others.
    picture: Option<Handle<Image>>,
}

impl Brush<'_> {
    /// A picture that is not as large as its box has edges that are not under the stroke.
    fn tuck_of(&self, fill: &FillSpec) -> f32 {
        match fill {
            FillSpec::Image { scale_mode, .. } if *scale_mode == ImageScaleMode::Fit => 0.0,
            _ => self.tuck,
        }
    }

    fn fill(&self, entity: &mut EntityCommands, fill: &FillSpec) {
        match fill {
            FillSpec::Solid {
                srgb,
                linear_veil_ink,
            } => {
                let ink = self.ink(*srgb, *linear_veil_ink);
                if self.above.clip.is_none() {
                    entity.insert(BackgroundColor(ink));
                    return;
                }
                let white = Handle::default();
                self.picture(entity, picture(white, ink, NodeImageMode::Stretch));
            }
            FillSpec::LinearGradient { from, to, stops } => {
                entity.insert(self.gradient((*from).into(), (*to).into(), stops));
            }
            FillSpec::Image {
                asset_path,
                scale_mode,
                crop_transform,
                tile_scale,
                tint_srgb,
                filters,
                ..
            } => {
                let tint = self.tint(*tint_srgb);
                let mode = mode(*scale_mode, *tile_scale);
                self.picture(entity, picture(self.image(asset_path), tint, mode));
                if let Some(fit) = UiPictureFit::of(*scale_mode, *crop_transform, self.size) {
                    entity.insert(fit);
                }
                filter(entity, *filters);
            }
            FillSpec::NineSlice {
                asset_path,
                slice,
                tint_srgb,
                filters,
            } => {
                let tint = self.tint(*tint_srgb);
                self.picture(entity, picture(self.image(asset_path), tint, sliced(slice)));
                filter(entity, *filters);
            }
            FillSpec::Arc {
                arc,
                srgb,
                linear_veil_ink,
            } => {
                let color = self.ink(*srgb, *linear_veil_ink);
                entity.insert(UiArc { arc: *arc, color });
                self.clip(entity, self.above.clip);
            }
        }
    }

    /// Bevy draws a picture over the border of its node. The material of a clipped one leaves it out.
    fn picture(&self, entity: &mut EntityCommands, mut picture: ImageNode) {
        let is_tucked = self.tuck > 0.0;
        if picture.image_mode == NodeImageMode::Stretch {
            let itself = is_tucked.then_some(entity.id());
            self.clip(entity, self.above.clip.or(itself));
        } else if is_tucked {
            picture.visual_box = VisualBox::PaddingBox;
        }
        entity.insert(picture);
    }

    fn clip(&self, entity: &mut EntityCommands, by: Option<Entity>) {
        if let Some(by) = by {
            entity.insert(RoundClip::new(by));
        }
    }

    fn ink(&self, srgb: [f32; 4], is_veil: bool) -> Color {
        let ink = if is_veil { veil } else { color };
        ink(srgb, self.above.opacity)
    }

    fn image(&self, path: &str) -> Handle<Image> {
        let image = self.picture.as_ref().or_else(|| self.images.get(path));
        image.cloned().unwrap_or_default()
    }

    /// The file is multiplied by the tint, as if it were drawn in white.
    fn tint(&self, tint: Option<[f32; 4]>) -> Color {
        let [r, g, b, a] = tint.unwrap_or(WHITE);
        icon_tint([1.0; 3], [r, g, b, a * self.above.opacity])
    }

    /// FigCraft measures a gradient in fractions of the box, so its bands lean with the box. Bevy
    /// runs one through the middle of the box, from the band of one corner to the band of the
    /// opposite corner. Both are linear in x and y, so the same bands come out at other stops.
    fn gradient(&self, from: Vec2, to: Vec2, stops: &[GradientStop]) -> BackgroundGradient {
        let run = to - from;
        let slope = run / run.length_squared().max(f32::EPSILON) / self.size;
        let steepness = slope.length().max(f32::EPSILON);
        let way = slope / steepness;
        let length = (self.size * way.abs()).element_sum().max(f32::EPSILON);
        let middle = (Vec2::splat(0.5) - from) * self.size;
        let stops = stops.iter().map(|stop| {
            let at = (stop.position / steepness - middle.dot(way)) / length + 0.5;
            ColorStop::percent(color(stop.srgb, self.above.opacity), 100.0 * at)
        });
        let angle = way.x.atan2(-way.y).rem_euclid(TAU);
        let gradient = LinearGradient {
            color_space: InterpolationColorSpace::Srgba,
            angle,
            stops: stops.collect(),
        };
        BackgroundGradient(vec![gradient.into()])
    }

    /// The shadows in the box, which the corners of the box cut, or else those of one around it.
    fn shade(&self, entity: &mut EntityCommands, spec: &UiNode) {
        if spec.inner_shadows.is_empty() {
            return;
        }
        entity.insert(InnerShadows::new(spec, self.above.opacity));
        self.clip(entity, self.above.clip.or(Some(self.of)));
    }

    /// An inside stroke is the border, which `border` gives its width. The others take no room.
    fn stroke(&self, entity: &mut EntityCommands, stroke: &StrokeSpec) {
        let opacity = self.above.opacity;
        let color = match &stroke.paint {
            StrokePaint::Solid { srgb } => color(*srgb, opacity),
            StrokePaint::LinearGradient { from, to, stops } => {
                let run = [*from, *to].map(Vec2::from);
                entity.insert(GradientStroke::new(self.of, stroke, run, stops, opacity));
                // It draws the corners of its own box, and may stand out of it.
                self.clip(entity, self.above.clip.filter(|by| *by != self.of));
                return;
            }
        };
        let offset = match stroke.align {
            StrokeAlign::Inside => {
                entity.insert(BorderColor::all(color));
                return;
            }
            StrokeAlign::Center => -0.5 * stroke.weight,
            StrokeAlign::Outside => 0.0,
        };
        entity.insert(Outline::new(px(stroke.weight), px(offset), color));
    }
}

/// Filters baked into the file are not listed, so what is left is for the shader.
fn filter(entity: &mut EntityCommands, filters: ImageFilterSpec) {
    if !filters.is_identity() {
        entity.insert(UiImageFilter(filters));
    }
}
