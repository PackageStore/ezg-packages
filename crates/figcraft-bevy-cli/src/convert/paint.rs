//! Fills and strokes of a layer, and the pictures they show.

use anyhow::Result;
use figcraft_bevy_schema::{
    BoxShadowSpec, Constraints, FillSpec, HConstraint, ImageFilterSpec, ImageScaleMode,
    InnerShadowSpec, LayoutSpec, NineSliceSpec, Rect, StrokePaint, StrokeSpec, UiNode, UiNodeKind,
    VConstraint, is_ink,
};

use super::{Converter, named};
use crate::assets::Source;
use crate::drawing::{Drawing, plain_arc};
use crate::images::ImageRef;
use crate::nine_slice::Plate;
use crate::raw::{RawEffect, RawFill};
use crate::resolve::Layer;

const WHOLE_PICTURE: [f64; 6] = [1.0, 0.0, 0.0, 1.0, 0.0, 0.0];

impl Converter<'_> {
    pub(super) fn fills(&mut self, layer: &Layer) -> Result<Vec<FillSpec>> {
        let mut specs = Vec::new();
        for fill in layer.node.fills.iter().flatten() {
            if fill.visible {
                specs.extend(self.fill(fill, layer)?);
            }
        }
        Ok(specs)
    }

    fn fill(&mut self, fill: &RawFill, layer: &Layer) -> Result<Option<FillSpec>> {
        if let Some(srgb) = fill.solid() {
            return Ok(Some(FillSpec::Solid {
                srgb,
                linear_veil_ink: is_veil(srgb, layer),
            }));
        }
        if let Some(image) = ImageRef::of(fill) {
            return self.picture(fill, image, layer).map(Some);
        }
        let Some((from, to, stops)) = fill.linear_gradient() else {
            self.notes.add("gradient that is not linear", &layer.node);
            return Ok(None);
        };
        Ok(Some(FillSpec::LinearGradient { from, to, stops }))
    }

    /// `None` when the layer is no arc or needs a picture of it.
    pub(super) fn arc(layer: &Layer) -> Option<FillSpec> {
        let (arc, srgb) = plain_arc(&layer.node)?;
        Some(FillSpec::Arc {
            arc,
            srgb,
            linear_veil_ink: is_veil(srgb, layer),
        })
    }

    fn picture(&mut self, fill: &RawFill, image: ImageRef, layer: &Layer) -> Result<FillSpec> {
        let scale_mode = named(fill.scale_mode.as_deref().unwrap_or("fill"))?;
        let is_tiled = scale_mode == ImageScaleMode::Tile;
        let lost = [(
            "turned picture in a fill",
            fill.rotation.is_some_and(|angle| angle != 0.0),
        )];
        self.notes.add_all(&layer.node, &lost);
        let crop = fill
            .crop
            .filter(|crop| scale_mode == ImageScaleMode::Crop && *crop != WHOLE_PICTURE);
        let image_hash = image.hash.clone();
        let size = self.store.size(&image.hash)?;
        Ok(FillSpec::Image {
            asset_path: self.assets.add(
                &image.file_name(),
                size.into(),
                None,
                Source::Picture(image),
            ),
            image_hash,
            scale_mode,
            crop_transform: crop.map(|crop| crop.map(|part| part as f32)),
            tile_scale: fill.scale.filter(|_| is_tiled).unwrap_or(1.0),
            tint_srgb: see_through(fill.opacity),
            filters: ImageFilterSpec::default(),
        })
    }

    pub(super) fn plate(&mut self, layer: &Layer) -> Result<FillSpec> {
        let plate = Plate::of(layer, &mut self.store)?.fitted(layer.node.size());
        let slice = NineSliceSpec {
            border: plate.border.map(|side| side as f32),
            max_corner_scale: plate.corner_scale as f32,
        };
        let (file, size) = (plate.file_name(), plate.size);
        Ok(FillSpec::NineSlice {
            asset_path: self
                .assets
                .add(&file, size, Some(slice), Source::Plate(plate)),
            slice,
            tint_srgb: None,
            filters: ImageFilterSpec::default(),
        })
    }

    pub(super) fn stroke(&mut self, layer: &Layer) -> Result<Option<StrokeSpec>> {
        let paints = layer.node.strokes.iter().flatten();
        let paints: Vec<&RawFill> = paints.filter(|paint| paint.visible).collect();
        let Some(stroke) = layer.node.stroke.as_ref().filter(|it| it.weight > 0.0) else {
            return Ok(None);
        };
        let Some(top) = paints.last() else {
            return Ok(None);
        };
        let paint = stroke_paint(top);
        let lost = [
            ("dashed stroke", !stroke.dashes.is_empty()),
            ("stroke of another weight on a side", stroke.sides.is_some()),
            ("stroke with several paints", paints.len() > 1),
            (
                "stroke of a picture or a gradient that is not linear",
                paint.is_none(),
            ),
        ];
        self.notes.add_all(&layer.node, &lost);
        let Some(paint) = paint else {
            return Ok(None);
        };
        Ok(Some(StrokeSpec {
            weight: stroke.weight as f32,
            align: named(&stroke.align)?,
            paint,
        }))
    }

    /// Shows the picture of a drawn shape. One that reaches over the box of the layer gets a node of its own in it.
    pub(super) fn drawn(&mut self, drawing: Drawing, node: &mut UiNode) {
        let image_hash = drawing.hash();
        let overhang = drawing.overhang as f32;
        let [width, height] = drawing.size.map(|side| side as f32);
        let (tint_srgb, pixels) = (drawing.tint, drawing.pixels);
        let file = format!("{image_hash}.png");
        let fill = FillSpec::Image {
            asset_path: self
                .assets
                .add(&file, pixels, None, Source::Drawing(drawing)),
            image_hash,
            scale_mode: ImageScaleMode::Crop,
            crop_transform: None,
            tile_scale: 1.0,
            tint_srgb,
            filters: ImageFilterSpec::default(),
        };
        if overhang == 0.0 {
            node.node_kind = UiNodeKind::Image;
            node.fills = vec![fill];
            return;
        }
        let rect = Rect {
            x: -overhang,
            y: -overhang,
            width,
            height,
        };
        let constraints = Constraints {
            horizontal: HConstraint::Scale,
            vertical: VConstraint::Scale,
        };
        let mut picture = UiNode::new(
            format!("{}-drawing", node.id),
            "Drawing",
            UiNodeKind::Image,
            LayoutSpec::absolute(rect, constraints),
        );
        picture.fills = vec![fill];
        node.children = vec![picture];
    }
}

fn stroke_paint(paint: &RawFill) -> Option<StrokePaint> {
    if let Some(srgb) = paint.solid() {
        return Some(StrokePaint::Solid { srgb });
    }
    let (from, to, stops) = paint.linear_gradient()?;
    Some(StrokePaint::LinearGradient { from, to, stops })
}

/// Those a box throws. Without a paint of its own its children throw them, which no box can.
pub(super) fn shadows(layer: &Layer, node: &UiNode) -> Vec<BoxShadowSpec> {
    if node.fills.is_empty() && node.stroke.is_none() {
        return Vec::new();
    }
    seen_effects(layer, "dropShadow")
        .map(|shadow| {
            let color_srgb = shadow.color.srgb(1.0);
            let [r, g, b, _] = color_srgb;
            BoxShadowSpec {
                offset: shadow.offset,
                blur: shadow.radius,
                spread: shadow.spread,
                color_srgb,
                linear_veil_ink: is_ink([r, g, b]),
            }
        })
        .collect()
}

/// Those the outline of a box throws into it, whether or not it has a paint.
pub(super) fn inner_shadows(layer: &Layer) -> Vec<InnerShadowSpec> {
    seen_effects(layer, "innerShadow")
        .map(|shadow| InnerShadowSpec {
            offset: shadow.offset,
            blur: shadow.radius,
            spread: shadow.spread,
            color_srgb: shadow.color.srgb(1.0),
        })
        .collect()
}

fn seen_effects<'a>(layer: &'a Layer, kind: &'a str) -> impl Iterator<Item = &'a RawEffect> {
    let effects = layer.node.effects.iter().flatten();
    effects.filter(move |it| it.is_seen() && it.effect_type == kind)
}

/// Whether a colour of the layer is ink that what is under it shows through.
fn is_veil([r, g, b, alpha]: [f32; 4], layer: &Layer) -> bool {
    alpha * layer.node.opacity.unwrap_or(1.0) < 1.0 && is_ink([r, g, b])
}

/// White, as see-through as the paint. `None` when it is not.
fn see_through(opacity: f32) -> Option<[f32; 4]> {
    (opacity < 1.0).then_some([1.0, 1.0, 1.0, opacity])
}
