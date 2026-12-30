//! The rounded boxes a layer tree draws, bottom first, with the corners of its art measured in the pixels.

use std::collections::HashMap;

use anyhow::{Context, Result};
use figcraft_bevy_schema::fitted_radii;

use crate::archive::FigCraftArchive;
use crate::contour::{Contour, Measured, Render};
use crate::geometry::Bounds;
use crate::images::{ImageRef, PictureStore, PixelRect};
use crate::nine_slice::Plate;
use crate::raw::{RawFill, RawStroke};
use crate::resolve::Layer;

const BOXES: [&str; 5] = ["frame", "rectangle", "component", "instance", "ellipse"];

/// A shape that a layer draws.
pub struct Shape {
    pub path: String,
    pub bounds: Bounds,
    /// The silhouette and the painted window. None on a plate with studs.
    pub contours: Vec<Contour>,
    /// A picture that is no plate. It holds what lies on it, but its own outline is drawn, not set.
    pub is_picture: bool,
}

pub struct ShapeReader<'a> {
    archive: &'a FigCraftArchive,
    picture_prefixes: &'a [String],
    art: ArtContours<'a>,
}

impl<'a> ShapeReader<'a> {
    /// A layer is a picture when its name, or that of its component or of the set of that, starts with one of the
    /// prefixes: neither it nor anything in it is read.
    pub fn new(archive: &'a FigCraftArchive, picture_prefixes: &'a [String]) -> Self {
        Self {
            archive,
            picture_prefixes,
            art: ArtContours::new(archive),
        }
    }

    pub fn shapes_of(&mut self, root: &Layer) -> Result<Vec<Shape>> {
        let mut shapes = Vec::new();
        self.collect(root, "", &mut shapes)?;
        Ok(shapes)
    }

    /// Every rounded box drawn under a layer, bottom first. What is inside art is no container.
    fn collect(&mut self, layer: &Layer, above: &str, shapes: &mut Vec<Shape>) -> Result<()> {
        if !layer.node.is_visible() || is_placeholder(layer) || self.is_picture(layer) {
            return Ok(());
        }
        let name = layer.node.name();
        let path = if above.is_empty() {
            name.to_string()
        } else {
            format!("{above} / {name}")
        };
        if let Some(contours) = self.contours_of(layer)? {
            shapes.push(Shape {
                path: path.clone(),
                bounds: drawn_bounds(layer),
                contours,
                is_picture: is_art(layer) && !layer.is_plate(),
            });
        }
        if is_art(layer) {
            return Ok(());
        }
        layer
            .children
            .iter()
            .try_for_each(|child| self.collect(child, &path, shapes))
    }

    /// `None` when the layer draws nothing or no rounded box.
    fn contours_of(&mut self, layer: &Layer) -> Result<Option<Vec<Contour>>> {
        let is_box = BOXES.contains(&layer.node.type_name()) && layer.world.is_axis_aligned();
        if !is_box || layer.bounds.short_side() < 1.0 {
            return Ok(None);
        }
        if is_art(layer) {
            let contours = self.art.of(layer)?;
            return Ok((!contours.is_empty() || layer.is_plate()).then_some(contours));
        }
        if !has_visible(&layer.node.strokes) && !has_visible(&layer.node.fills) {
            return Ok(None);
        }
        let grown = outer_stroke(layer);
        let radii = own_radii(layer).map(|radius| if radius > 0.0 { radius + grown } else { 0.0 });
        Ok(Some(vec![Contour {
            bounds: drawn_bounds(layer),
            radii,
        }]))
    }

    fn is_picture(&self, layer: &Layer) -> bool {
        let document = &self.archive.document;
        let component = document.component_of(&layer.node);
        let set = component.and_then(|it| document.set_of(it));
        let mut family = [Some(&layer.node), component, set].into_iter().flatten();
        family.any(|it| self.is_picture_name(it.name()))
    }

    pub fn is_picture_name(&self, name: &str) -> bool {
        has_prefix(name, self.picture_prefixes)
    }
}

/// Whether a name starts with one of the prefixes.
pub fn has_prefix(name: &str, prefixes: &[String]) -> bool {
    prefixes.iter().any(|prefix| name.starts_with(prefix))
}

/// Measures the art of a document, each picture once per size it is drawn at.
struct ArtContours<'a> {
    store: PictureStore<'a>,
    seen: HashMap<String, Vec<Measured>>,
}

impl<'a> ArtContours<'a> {
    fn new(archive: &'a FigCraftArchive) -> Self {
        Self {
            store: PictureStore::new(archive),
            seen: HashMap::new(),
        }
    }

    fn of(&mut self, layer: &Layer) -> Result<Vec<Contour>> {
        let key = art_key(layer);
        if !self.seen.contains_key(&key) {
            let measured = if layer.is_plate() {
                self.measure_plate(layer)?
            } else {
                self.measure_picture(layer)
                    .with_context(|| format!("picture on layer {}", layer.node.name()))?
            };
            self.seen.insert(key.clone(), measured);
        }
        Ok(self.seen[&key]
            .iter()
            .map(|measured| measured.placed_in(&layer.bounds))
            .collect())
    }

    /// The corners of a plate keep their size, so its picture tells them for every size of the plate.
    fn measure_plate(&mut self, layer: &Layer) -> Result<Vec<Measured>> {
        let plate = Plate::of(layer, &mut self.store)?;
        let pixels = plate.pixels(&mut self.store)?;
        let size =
            [pixels.width(), pixels.height()].map(|side| f64::from(side) * plate.corner_scale);
        let render = Render::new(&pixels, size);
        Ok(render
            .silhouette([0.0; 4])
            .into_iter()
            .chain(render.window())
            .collect())
    }

    fn measure_picture(&mut self, layer: &Layer) -> Result<Vec<Measured>> {
        let Some((fill, image)) = layer
            .node
            .image_fill()
            .and_then(|fill| Some((fill, ImageRef::of(fill)?)))
        else {
            return Ok(Vec::new());
        };
        let picture = self.store.picture(&image.hash)?;
        let rect = shown_part(fill, picture.dimensions(), &layer.bounds)?;
        let part = image::imageops::crop_imm(&*picture, rect.x, rect.y, rect.width, rect.height)
            .to_image();
        let radii = own_radii(layer);
        if part.pixels().all(|pixel| pixel.0[3] == u8::MAX) {
            return Ok(vec![Measured {
                insets: [0.0; 4],
                radii,
            }]);
        }
        let render = Render::new(&part, [layer.bounds.width(), layer.bounds.height()]);
        Ok(render.silhouette(radii).into_iter().collect())
    }
}

/// `fill` cuts the picture to the shape of its box around the centre; a crop matrix says its part itself.
fn shown_part(fill: &RawFill, size: (u32, u32), bounds: &Bounds) -> Result<PixelRect> {
    if fill.scale_mode.as_deref() != Some("fill") {
        return PixelRect::of_crop(fill.crop, size);
    }
    let (width, height) = (f64::from(size.0), f64::from(size.1));
    let scale = (bounds.width() / width).max(bounds.height() / height);
    let (part_x, part_y) = (
        bounds.width() / scale / width,
        bounds.height() / scale / height,
    );
    PixelRect::of_crop(
        Some([
            part_x,
            0.0,
            0.0,
            part_y,
            (1.0 - part_x) / 2.0,
            (1.0 - part_y) / 2.0,
        ]),
        size,
    )
}

fn art_key(layer: &Layer) -> String {
    if layer.is_plate() {
        let fills: Vec<_> = layer
            .children
            .iter()
            .map(|slice| slice.node.image_fill())
            .collect();
        return format!("{fills:?} {:?}", layer.children[0].node.width);
    }
    let size = (layer.bounds.width(), layer.bounds.height());
    format!(
        "{:?} {size:?} {:?}",
        layer.node.image_fill(),
        layer.node.corners
    )
}

fn is_art(layer: &Layer) -> bool {
    layer.is_plate() || layer.node.image_fill().is_some()
}

fn is_placeholder(layer: &Layer) -> bool {
    let bind = layer.node.bind();
    bind.is_some_and(|bind| bind.is_placeholder_skipped())
}

fn has_visible(paints: &Option<Vec<RawFill>>) -> bool {
    paints.iter().flatten().any(|paint| paint.visible)
}

/// How far the stroke stands out of the layer.
fn outer_stroke(layer: &Layer) -> f64 {
    let stroke = layer.node.stroke.as_ref();
    stroke
        .filter(|_| has_visible(&layer.node.strokes))
        .map_or(0.0, RawStroke::outset)
}

fn drawn_bounds(layer: &Layer) -> Bounds {
    let grown = if is_art(layer) {
        0.0
    } else {
        outer_stroke(layer)
    };
    layer.bounds.inset([-grown; 4])
}

/// In the order top left, top right, bottom right, bottom left, as they fit on the box.
pub fn own_radii(layer: &Layer) -> [f64; 4] {
    if layer.node.type_name() == "ellipse" {
        return [layer.bounds.short_side() / 2.0; 4];
    }
    let radii = layer.node.corners.unwrap_or_default().radii;
    fitted_radii(radii, [layer.bounds.width(), layer.bounds.height()])
}
