//! The PNGs an export needs. They are planned while the layers are read and written once at the end.

use std::collections::BTreeMap;
use std::path::Path;

use anyhow::{Context, Result};
use figcraft_bevy_schema::{AssetEntry, ImageAsset, NineSliceSpec};

use crate::drawing::{self, Drawing};
use crate::files::write;
use crate::images::{ImageRef, PictureStore, encode_png};
use crate::nine_slice::{Plate, PlatePicture};

/// Where the pixels of a PNG come from.
pub enum Source {
    Picture(ImageRef),
    Plate(Plate),
    Drawing(Drawing),
}

struct Planned {
    entry: AssetEntry,
    source: Source,
}

pub struct Assets {
    /// What leads from an exported `*.ui.json` to a PNG.
    folder: String,
    planned: BTreeMap<String, Planned>,
}

impl Assets {
    pub fn new(folder: String) -> Self {
        Self {
            folder,
            planned: BTreeMap::new(),
        }
    }

    /// Plans `file` and returns its path as the exported files name it.
    pub fn add(
        &mut self,
        file: &str,
        pixel_size: [u32; 2],
        nine_slice: Option<NineSliceSpec>,
        source: Source,
    ) -> String {
        let path = format!("{}{file}", self.folder);
        let planned = self.planned.entry(file.to_string()).or_insert_with(|| {
            let image = ImageAsset {
                sha256: source.hash(file),
                path: path.clone(),
                pixel_size,
                baked_filters: source.filters(),
            };
            Planned {
                entry: AssetEntry {
                    image,
                    nine_slice: None,
                },
                source,
            }
        });
        planned.entry.nine_slice = planned.entry.nine_slice.or(nine_slice);
        path
    }

    pub fn entries(&self) -> impl Iterator<Item = &AssetEntry> {
        self.planned.values().map(|planned| &planned.entry)
    }

    /// Writes every PNG that `is_there` does not know by its path, and returns how many.
    pub fn write(
        &self,
        out: &Path,
        store: &mut PictureStore,
        is_there: impl Fn(&str) -> bool,
    ) -> Result<usize> {
        let mut written = 0;
        let mut drawings = BTreeMap::new();
        for (file, Planned { entry, source }) in &self.planned {
            if is_there(&entry.image.path) {
                continue;
            }
            written += 1;
            let png = match source {
                Source::Drawing(drawing) => {
                    drawings.insert(entry.image.sha256.as_str(), drawing);
                    continue;
                }
                Source::Picture(image) => store.png_of(image),
                Source::Plate(plate) => match &plate.picture {
                    PlatePicture::Whole(image) => store.png_of(image),
                    _ => encode_png(&plate.pixels(store)?),
                },
            };
            write(&out.join(file), &png.with_context(|| file.clone())?)?;
        }
        drawing::draw(&drawings, out)?;
        Ok(written)
    }
}

impl Source {
    fn image(&self) -> Option<&ImageRef> {
        match self {
            Self::Picture(image) => Some(image),
            Self::Plate(plate) => match &plate.picture {
                PlatePicture::Whole(image) => Some(image),
                _ => None,
            },
            Self::Drawing(_) => None,
        }
    }

    /// Of the picture in the design. One that is made for the export has the hash in its name.
    fn hash(&self, file: &str) -> String {
        let made = || file.trim_end_matches(".png").to_string();
        self.image().map_or_else(made, |image| image.hash.clone())
    }

    fn filters(&self) -> Option<figcraft_bevy_schema::ImageFilterSpec> {
        let filters = self.image()?.filters;
        (!filters.is_identity()).then_some(filters)
    }
}
