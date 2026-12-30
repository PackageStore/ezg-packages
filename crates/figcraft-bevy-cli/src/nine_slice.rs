//! 9-slice plates: a layer whose nine children `slice_<row>_<column>` each show one cell of the picture.

mod squeeze;

use anyhow::{Context, Result, ensure};
use image::{GenericImage, GenericImageView, RgbaImage};

use crate::files::sha256_hex;
use crate::images::{ImageRef, PictureStore, PixelRect};
use crate::raw::{RawDocument, RawNode};
use crate::resolve::Layer;

const SLICE_PREFIX: &str = "slice_";
const SIDE: usize = 3;

/// Whether these are the names of the children of a plate.
pub fn is_plate<'a>(mut child_names: impl Iterator<Item = &'a str>) -> bool {
    let is_slice = |name: &str| name.starts_with(SLICE_PREFIX);
    child_names.next().is_some_and(is_slice) && child_names.all(is_slice)
}

impl Layer {
    pub fn is_plate(&self) -> bool {
        is_plate(self.children.iter().map(|child| child.node.name()))
    }
}

impl RawDocument {
    /// The plates drawn as such: the masters, without the instances that repeat them.
    pub fn plate_masters(&self) -> impl Iterator<Item = &RawNode> {
        self.nodes.values().filter(|node| {
            let names = node
                .children
                .iter()
                .filter_map(|id| self.nodes.get(id))
                .map(RawNode::name);
            !node.mirror && is_plate(names)
        })
    }
}

/// One cell of a plate: a part of a picture and the size it is drawn at.
pub struct Cell {
    image: ImageRef,
    rect: PixelRect,
    size: [f64; 2],
}

/// Where the pixels of a plate come from.
pub enum PlatePicture {
    /// The cells lie in one picture the way they lie in the plate: that picture is the plate.
    Whole(ImageRef),
    /// The nine cells by row and column, put together in one picture of their own.
    Stitched(Vec<Vec<Cell>>),
    /// This plate, with a smaller middle.
    Squeezed(Box<Plate>),
}

pub struct Plate {
    pub picture: PlatePicture,
    /// Of the picture, in pixels.
    pub size: [u32; 2],
    /// Pixels the stretching leaves alone: left, top, right, bottom.
    pub border: [u32; 4],
    /// Design units one pixel of a corner is drawn at.
    pub corner_scale: f64,
}

impl Plate {
    pub fn of(plate: &Layer, store: &mut PictureStore) -> Result<Self> {
        let cells =
            cells_of(plate, store).with_context(|| format!("plate {}", plate.node.name()))?;
        let first = &cells[0][0];
        let last = &cells[SIDE - 1][SIDE - 1];
        let border = [
            first.rect.width,
            first.rect.height,
            last.rect.width,
            last.rect.height,
        ];
        let corner_scale = first.size[0] / f64::from(first.rect.width);
        let size = size_of(&cells).with_context(|| format!("plate {}", plate.node.name()))?;
        let picture = match whole_picture(&cells, size, store)? {
            Some(image) => PlatePicture::Whole(image),
            None => PlatePicture::Stitched(cells),
        };
        Ok(Self {
            picture,
            size,
            border,
            corner_scale,
        })
    }

    pub fn pixels(&self, store: &mut PictureStore) -> Result<RgbaImage> {
        match &self.picture {
            PlatePicture::Whole(image) => store.baked(image),
            PlatePicture::Stitched(cells) => stitch(cells, self.size, store),
            PlatePicture::Squeezed(whole) => {
                let pixels = whole.pixels(store)?;
                Ok(squeeze::squeeze(&pixels, whole.border, self.size))
            }
        }
    }

    /// A picture that is made for the export is named after what it is made of.
    pub fn file_name(&self) -> String {
        let recipe: String = match &self.picture {
            PlatePicture::Whole(image) => return image.file_name(),
            PlatePicture::Stitched(cells) => cells
                .iter()
                .flatten()
                .map(|cell| format!("{} {:?}\n", cell.image.file_name(), cell.rect))
                .collect(),
            PlatePicture::Squeezed(whole) => {
                format!("{} {:?} {:?}", whole.file_name(), whole.border, self.size)
            }
        };
        format!("{}.png", sha256_hex(recipe.as_bytes()))
    }
}

/// The nine cells by row and column.
fn cells_of(plate: &Layer, store: &mut PictureStore) -> Result<Vec<Vec<Cell>>> {
    ensure!(
        plate.children.len() == SIDE * SIDE,
        "{} slices are not a full 3x3 grid",
        plate.children.len()
    );
    let mut grid = Vec::with_capacity(SIDE);
    for row in 0..SIDE {
        let mut cells = Vec::with_capacity(SIDE);
        for column in 0..SIDE {
            let name = format!("{SLICE_PREFIX}{row}_{column}");
            let slice = plate
                .children
                .iter()
                .find(|child| child.node.name() == name);
            cells.push(cell_of(
                &slice.with_context(|| format!("{name} is missing"))?.node,
                store,
            )?);
        }
        grid.push(cells);
    }
    Ok(grid)
}

fn cell_of(slice: &RawNode, store: &mut PictureStore) -> Result<Cell> {
    let fill = slice
        .image_fill()
        .with_context(|| format!("{} shows no picture", slice.name()))?;
    let image = ImageRef::of(fill).with_context(|| format!("{} shows no picture", slice.name()))?;
    let rect = PixelRect::of_crop(fill.crop, store.size(&image.hash)?)?;
    Ok(Cell {
        image,
        rect,
        size: slice.size(),
    })
}

/// Of the picture the cells make up. They have to line up in rows and columns.
fn size_of(cells: &[Vec<Cell>]) -> Result<[u32; 2]> {
    for row in cells {
        for (cell, above) in row.iter().zip(&cells[0]) {
            ensure!(
                (cell.rect.width, cell.rect.height) == (above.rect.width, row[0].rect.height),
                "the slices do not line up in rows and columns"
            );
        }
    }
    Ok([
        cells[0].iter().map(|cell| cell.rect.width).sum(),
        cells.iter().map(|row| row[0].rect.height).sum(),
    ])
}

fn whole_picture(
    cells: &[Vec<Cell>],
    size: [u32; 2],
    store: &mut PictureStore,
) -> Result<Option<ImageRef>> {
    let image = &cells[0][0].image;
    let lies_in_it = placed(cells)
        .all(|(cell, x, y)| cell.image == *image && (cell.rect.x, cell.rect.y) == (x, y));
    let is_all_of_it = lies_in_it && store.size(&image.hash)? == size.into();
    Ok(is_all_of_it.then(|| image.clone()))
}

fn stitch(cells: &[Vec<Cell>], size: [u32; 2], store: &mut PictureStore) -> Result<RgbaImage> {
    let mut stitched = RgbaImage::new(size[0], size[1]);
    for (cell, x, y) in placed(cells) {
        let pixels = store.baked(&cell.image)?;
        let part = pixels.view(cell.rect.x, cell.rect.y, cell.rect.width, cell.rect.height);
        stitched.copy_from(&*part, x, y)?;
    }
    Ok(stitched)
}

/// Every cell with its place in the picture of the plate.
fn placed(cells: &[Vec<Cell>]) -> impl Iterator<Item = (&Cell, u32, u32)> {
    cells
        .iter()
        .scan(0, |y, row| {
            let top = *y;
            *y += row[0].rect.height;
            Some((row, top))
        })
        .flat_map(|(row, y)| {
            row.iter().scan(0, move |x, cell| {
                let left = *x;
                *x += cell.rect.width;
                Some((cell, left, y))
            })
        })
}
