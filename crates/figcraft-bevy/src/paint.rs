//! Fills and strokes of a node.

use std::f32::consts::TAU;

use bevy::platform::collections::HashMap;
use bevy::prelude::*;
use bevy::ui::widget::NodeImageMode;
use bevy::ui::{BackgroundGradient, ColorStop, InterpolationColorSpace, LinearGradient, UiRect};
use figcraft_bevy_schema::{
    FillSpec, GradientStop, ImageFilterSpec, ImageScaleMode, StrokeAlign, StrokeSpec, UiNode,
};

use crate::arc::UiArc;
use crate::clip::{RoundClip, outgrows_bevy};
use crate::color::{color, icon_tint, veil};
use crate::filter::UiImageFilter;
use crate::picture::{UiPictureFit, UiPictureLayers, mode, picture, sliced};
use crate::place::{border, inside_stroke};
use crate::shadow::cast;

const WHITE: [f32; 4] = [1.0; 4];

/// What a node takes from all that is above it.
#[derive(Debug, Clone, Copy)]
pub(crate) struct Above {
    pub opacity: f32,
    /// The nearest box that clips with round corners. Below none of them, a node with corners that
    /// Bevy would not draw is its own.
    pub clip: Option<Entity>,
}

/// Draws the shadows, the fills and the stroke of `spec`. Returns the nodes that lie under its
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
    let brush = Brush {
        size: Vec2::new(rect.width, rect.height),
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
        return layers;
    }
    let layer = layer_node(spec);
    let mut pictures = Vec::new();
    for fill in &spec.fills {
        let mut entity = commands.spawn((layer.clone(), Pickable::IGNORE));
        brush.fill(&mut entity, fill);
        layers.push(entity.id());
        if is_picture(fill) {
            pictures.push(entity.id());
        }
    }
    if !pictures.is_empty() {
        commands.entity(entity).insert(UiPictureLayers(pictures));
    }
    if let Some(stroke) = &spec.stroke {
        let node = Node {
            border: UiRect::all(px(inside_stroke(spec))),
            ..layer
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
/// where a border would.
fn is_pile(spec: &UiNode, above: Above) -> bool {
    if inside_stroke(spec) > border(spec) {
        return true;
    }
    match spec.fills.as_slice() {
        [] => false,
        // One that is clipped is a picture.
        [FillSpec::Solid { .. }] if above.clip.is_none() => false,
        [FillSpec::Image { scale_mode, .. }] if *scale_mode == ImageScaleMode::Fit => true,
        [_] => spec.stroke.is_some(),
        _ => true,
    }
}

/// Covers the border of its parent too.
fn layer_node(spec: &UiNode) -> Node {
    let edge = px(-border(spec));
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
    size: Vec2,
    above: Above,
    images: &'a HashMap<String, Handle<Image>>,
    /// Instead of all others.
    picture: Option<Handle<Image>>,
}

impl Brush<'_> {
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
                entity.insert(picture(self.image(asset_path), tint, sliced(slice)));
                filter(entity, *filters);
            }
            FillSpec::Arc {
                arc,
                srgb,
                linear_veil_ink,
            } => {
                let color = self.ink(*srgb, *linear_veil_ink);
                entity.insert(UiArc { arc: *arc, color });
                self.clip(entity);
            }
        }
    }

    fn picture(&self, entity: &mut EntityCommands, picture: ImageNode) {
        let is_whole = picture.image_mode == NodeImageMode::Stretch;
        entity.insert(picture);
        if is_whole {
            self.clip(entity);
        }
    }

    fn clip(&self, entity: &mut EntityCommands) {
        if let Some(clip) = self.above.clip {
            entity.insert(RoundClip::new(clip));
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

    /// An inside stroke is the border, which `border` gives its width. The others take no room.
    fn stroke(&self, entity: &mut EntityCommands, stroke: &StrokeSpec) {
        let color = color(stroke.srgb, self.above.opacity);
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
