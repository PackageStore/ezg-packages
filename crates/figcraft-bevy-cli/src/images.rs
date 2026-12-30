//! Pictures of a design: decoding, filter baking, and the PNGs and 9-slice summary of `extract-images`.

use std::collections::{BTreeMap, HashMap};
use std::io::Cursor;
use std::path::Path;
use std::rc::Rc;

use anyhow::{Context, Result, ensure};
use image::{ImageFormat, RgbaImage};
use serde::Serialize;

use crate::archive::FigCraftArchive;
use crate::files::{create_dir, write};
use crate::nine_slice::{Plate, PlatePicture};
use crate::raw::{NodeId, RawFill, RawImageFilters, RawNode};

pub const NINE_SLICE_SUMMARY: &str = "nine_slices.json";

impl RawNode {
    /// The visible picture on top of the others.
    pub fn image_fill(&self) -> Option<&RawFill> {
        self.fills
            .iter()
            .flatten()
            .rfind(|fill| fill.visible && fill.image.is_some())
    }
}

/// A picture with the filters a fill puts on it.
#[derive(Debug, Clone, PartialEq)]
pub struct ImageRef {
    pub hash: String,
    pub filters: RawImageFilters,
}

impl ImageRef {
    pub fn of(fill: &RawFill) -> Option<Self> {
        Some(Self {
            hash: fill.image.clone()?,
            filters: fill.filters.unwrap_or_default(),
        })
    }

    /// `<hash>.png`, or `<hash>_<filter tag>.png` for a filtered variant.
    pub fn file_name(&self) -> String {
        if self.filters.is_identity() {
            return format!("{}.png", self.hash);
        }
        format!("{}_{}.png", self.hash, self.filters.cache_suffix())
    }
}

/// A part of a picture, in pixels.
#[derive(Debug, Clone, Copy, PartialEq)]
pub struct PixelRect {
    pub x: u32,
    pub y: u32,
    pub width: u32,
    pub height: u32,
}

impl PixelRect {
    /// The part a `crop` matrix shows. Without one it is the whole picture.
    pub fn of_crop(crop: Option<[f64; 6]>, (width, height): (u32, u32)) -> Result<Self> {
        let Some([a, b, c, d, tx, ty]) = crop else {
            return Ok(Self {
                x: 0,
                y: 0,
                width,
                height,
            });
        };
        ensure!(
            b == 0.0 && c == 0.0 && a > 0.0 && d > 0.0,
            "a turned or flipped crop cannot be cut out"
        );
        let pixels = |part: f64, all: u32| (part * f64::from(all)).round().max(0.0) as u32;
        let (x, y) = (pixels(tx, width), pixels(ty, height));
        let rect = Self {
            x,
            y,
            width: pixels(a, width),
            height: pixels(d, height),
        };
        ensure!(
            rect.width > 0 && rect.height > 0,
            "an empty crop cannot be cut out"
        );
        ensure!(
            x + rect.width <= width && y + rect.height <= height,
            "the crop reaches outside the picture"
        );
        Ok(rect)
    }
}

/// Decodes each picture of an archive once.
pub struct PictureStore<'a> {
    archive: &'a FigCraftArchive,
    sizes: HashMap<&'a str, (u32, u32)>,
    pictures: HashMap<String, Rc<RgbaImage>>,
}

impl<'a> PictureStore<'a> {
    pub fn new(archive: &'a FigCraftArchive) -> Self {
        let index = archive.document.image_index.iter();
        Self {
            archive,
            sizes: index
                .map(|entry| (entry.hash.as_str(), (entry.width, entry.height)))
                .collect(),
            pictures: HashMap::new(),
        }
    }

    /// Width and height of a picture. The index of the file tells them without decoding it.
    pub fn size(&mut self, hash: &str) -> Result<(u32, u32)> {
        match self.sizes.get(hash) {
            Some(size) => Ok(*size),
            None => Ok(self.picture(hash)?.dimensions()),
        }
    }

    pub fn picture(&mut self, hash: &str) -> Result<Rc<RgbaImage>> {
        if let Some(picture) = self.pictures.get(hash) {
            return Ok(Rc::clone(picture));
        }
        let bytes = self.archive.image_bytes(hash)?;
        let decoded = image::load_from_memory(&bytes)
            .with_context(|| format!("picture {hash} does not decode"))?;
        let picture = Rc::new(decoded.into_rgba8());
        self.pictures.insert(hash.to_string(), Rc::clone(&picture));
        Ok(picture)
    }

    /// The pixels with the filters of the fill applied.
    pub fn baked(&mut self, image: &ImageRef) -> Result<RgbaImage> {
        let mut pixels = RgbaImage::clone(&*self.picture(&image.hash)?);
        if !image.filters.is_identity() {
            pixels
                .pixels_mut()
                .for_each(|pixel| pixel.0 = image.filters.apply_pixel_rgba8(pixel.0));
        }
        Ok(pixels)
    }

    /// A PNG of the picture. An unfiltered PNG keeps its stored bytes.
    pub fn png_of(&mut self, image: &ImageRef) -> Result<Vec<u8>> {
        let stored = self.archive.image_bytes(&image.hash)?;
        if image.filters.is_identity()
            && image::guess_format(&stored).ok() == Some(ImageFormat::Png)
        {
            return Ok(stored);
        }
        encode_png(&self.baked(image)?)
    }
}

pub fn encode_png(pixels: &RgbaImage) -> Result<Vec<u8>> {
    let mut bytes = Cursor::new(Vec::new());
    pixels.write_to(&mut bytes, ImageFormat::Png)?;
    Ok(bytes.into_inner())
}

/// Every picture a layer shows, once per set of filters, by file name.
pub fn referenced_images(archive: &FigCraftArchive) -> BTreeMap<String, ImageRef> {
    let images = archive.document.image_fills().filter_map(ImageRef::of);
    images.map(|image| (image.file_name(), image)).collect()
}

#[derive(Debug, Clone, PartialEq, Serialize)]
pub struct NineSliceEntry {
    pub id: NodeId,
    pub name: String,
    pub image: String,
    pub size: [u32; 2],
    /// Pixels of the picture: left, top, right, bottom.
    pub border: [u32; 4],
    /// Design units one pixel of a corner is drawn at.
    pub corner_scale: f64,
}

#[derive(Debug, Default)]
pub struct Extraction {
    /// Names of the PNGs, in order.
    pub files: Vec<String>,
    pub filtered: usize,
    pub nine_slices: Vec<NineSliceEntry>,
}

/// Writes the PNG of every referenced picture and filtered variant, and the summary of the 9-slice plates.
pub fn extract_images(archive: &FigCraftArchive, out: &Path) -> Result<Extraction> {
    create_dir(out)?;
    let mut store = PictureStore::new(archive);
    let mut extraction = Extraction::default();
    for (file, image) in referenced_images(archive) {
        write(&out.join(&file), &store.png_of(&image)?)?;
        extraction.filtered += usize::from(!image.filters.is_identity());
        extraction.files.push(file);
    }
    for master in archive.document.plate_masters() {
        let plate = Plate::of(&archive.document.layer_tree(master.id)?, &mut store)?;
        let image = plate.file_name();
        if let PlatePicture::Stitched(_) = plate.picture {
            write(&out.join(&image), &encode_png(&plate.pixels(&mut store)?)?)?;
            extraction.files.push(image.clone());
        }
        extraction.nine_slices.push(NineSliceEntry {
            id: master.id,
            name: master.name().to_string(),
            image,
            size: plate.size,
            border: plate.border,
            corner_scale: plate.corner_scale,
        });
    }
    write(
        &out.join(NINE_SLICE_SUMMARY),
        &serde_json::to_vec_pretty(&extraction.nine_slices)?,
    )?;
    extraction.files.sort();
    extraction.files.dedup();
    Ok(extraction)
}
