//! Letters as sharp as in the design file. Bevy draws a letter once, for a whole pixel of the screen, and
//! smears it where it stands between two. FigCraft draws every letter for the place it stands at.

use std::hash::BuildHasher;

use bevy::asset::RenderAssetUsages;
use bevy::ecs::system::SystemParam;
use bevy::image::ToExtents;
use bevy::platform::collections::HashMap;
use bevy::platform::hash::FixedHasher;
use bevy::prelude::*;
use bevy::render::render_resource::{TextureDimension, TextureFormat};
use bevy::text::{
    ComputedTextBlock, FontAtlas, FontSmoothing, GlyphAtlasInfo, PositionedGlyph, ScaleCx,
    TextLayoutInfo,
};
use bevy::ui::{ComputedNode, UiGlobalTransform};
use parley::{Brush, Run};
use swash::FontRef;
use swash::scale::{Render, Source};
use swash::zeno::{Format, Vector};

use super::letters::Letters;

/// Places of a letter within a pixel, along each axis. More of them look no closer to the design.
const PARTS: f32 = 4.0;
/// Side of a sheet that holds any letter but the largest, as Bevy has it.
const SHEET: u32 = 512;
/// Empty texels that a sheet needs around a letter.
const PADDING: u32 = 2;

/// A letter as it looks at one place within a pixel.
#[derive(Debug, Clone, Copy, PartialEq, Eq, Hash)]
struct Letter {
    font: u64,
    index: u32,
    size_bits: u32,
    /// Hash of the weight and the other axes of a variable font.
    axes: u64,
    glyph: u16,
    part: UVec2,
}

/// The letters drawn so far, of all fonts and sizes.
#[derive(Resource, Default)]
pub(crate) struct LetterSheets {
    /// `None` for one without an outline, such as a space.
    letters: HashMap<Letter, Option<GlyphAtlasInfo>>,
    sheets: Vec<FontAtlas>,
}

#[derive(SystemParam)]
pub(crate) struct Pencil<'w> {
    drawn: ResMut<'w, LetterSheets>,
    images: ResMut<'w, Assets<Image>>,
    scaler: ResMut<'w, ScaleCx>,
}

type Text = (
    &'static Letters,
    &'static ComputedTextBlock,
    &'static ComputedNode,
    &'static UiGlobalTransform,
    &'static mut TextLayoutInfo,
);
type Moved = Or<(
    Changed<Letters>,
    Changed<ComputedNode>,
    Changed<UiGlobalTransform>,
)>;

/// Runs after `set_letters`, for new letters and for those that moved.
pub(crate) fn sharpen(mut pencil: Pencil, mut texts: Query<Text, Moved>) {
    for (letters, text, node, at, mut placed) in &mut texts {
        // A text that is turned or scaled does not stand on the pixels of the screen.
        let is_flat = at.matrix2 == Mat2::IDENTITY;
        let corner = is_flat.then(|| at.translation + node.content_box().min);
        // Whatever moved the text has it drawn anew. One more change would have `set_letters` run again.
        let glyphs = &mut placed.bypass_change_detection().glyphs;
        let mut glyphs = glyphs.iter_mut().zip(letters.pens());
        for line in text.buffer().lines() {
            for run in line.runs() {
                pencil.draw_run(&run, corner, &mut glyphs);
            }
        }
    }
}

/// The nearest place to `pen` that a letter is drawn for, and which one of its pixel that is. `corner`
/// is where the text stands on the screen.
fn snap(pen: Vec2, corner: Option<Vec2>) -> (Vec2, UVec2) {
    let Some(corner) = corner else {
        return (pen, UVec2::ZERO);
    };
    let parts = ((corner + pen) * PARTS).round();
    let part = parts.rem_euclid(Vec2::splat(PARTS));
    (parts / PARTS - corner, part.as_uvec2())
}

impl Pencil<'_> {
    fn draw_run<'a, B: Brush>(
        &mut self,
        run: &Run<B>,
        corner: Option<Vec2>,
        shown: &mut impl Iterator<Item = (&'a mut PositionedGlyph, &'a Vec2)>,
    ) {
        let axes = FixedHasher.hash_one(run.normalized_coords());
        let glyphs = run.visual_clusters().flat_map(|it| it.glyphs());
        for (glyph, (shown, pen)) in glyphs.zip(shown) {
            // A letter with colours of its own stays as Bevy draws it.
            if !shown.atlas_info.is_alpha_mask {
                continue;
            }
            let (pen, part) = snap(*pen, corner);
            let letter = Letter {
                font: run.font().data.id(),
                index: run.font().index,
                size_bits: run.font_size().to_bits(),
                axes,
                glyph: glyph.id as u16,
                part,
            };
            if let Some(info) = self.find_or_draw(letter, run) {
                shown.position = pen + info.offset + 0.5 * info.rect.size();
                shown.atlas_info = info;
            }
        }
    }

    fn find_or_draw<B: Brush>(&mut self, letter: Letter, run: &Run<B>) -> Option<GlyphAtlasInfo> {
        if let Some(found) = self.drawn.letters.get(&letter) {
            return found.clone();
        }
        let info = self
            .draw(letter, run)
            .and_then(|(picture, offset)| self.drawn.add(&picture, offset, &mut self.images));
        self.drawn.letters.insert(letter, info.clone());
        info
    }

    /// The picture of a letter, and where its corner is from the pen.
    fn draw<B: Brush>(&mut self, letter: Letter, run: &Run<B>) -> Option<(Image, Vec2)> {
        let font = FontRef::from_index(run.font().data.as_ref(), letter.index as usize)?;
        let mut scaler = self
            .scaler
            .builder_with_id(font, [letter.font, letter.index.into()])
            .size(run.font_size())
            .normalized_coords(run.normalized_coords())
            .build();
        let part = letter.part.as_vec2() / PARTS;
        let drawn = Render::new(&[Source::Outline])
            .format(Format::Alpha)
            // A font counts upwards.
            .offset(Vector::new(part.x, -part.y))
            .render(&mut scaler, letter.glyph)?;
        let place = drawn.placement;
        if place.width == 0 || place.height == 0 {
            return None;
        }
        let texels = drawn.data.iter().flat_map(|alpha| [255, 255, 255, *alpha]);
        let picture = Image::new(
            UVec2::new(place.width, place.height).to_extents(),
            TextureDimension::D2,
            texels.collect(),
            TextureFormat::Rgba8UnormSrgb,
            RenderAssetUsages::MAIN_WORLD,
        );
        let corner = Vec2::new(place.left as f32, -place.top as f32);
        Some((picture, corner - part))
    }
}

impl LetterSheets {
    fn add(
        &mut self,
        picture: &Image,
        offset: Vec2,
        images: &mut Assets<Image>,
    ) -> Option<GlyphAtlasInfo> {
        let mut sheets = self.sheets.iter_mut();
        let room = sheets.find_map(|sheet| put(sheet, picture, images));
        let (texture, rect) = room.or_else(|| {
            let side = picture.size().max_element() + 2 * PADDING;
            let size = UVec2::splat(side.next_power_of_two().max(SHEET));
            let mut sheet = FontAtlas::new(images, size, FontSmoothing::AntiAliased);
            let room = put(&mut sheet, picture, images);
            self.sheets.push(sheet);
            room
        })?;
        Some(GlyphAtlasInfo {
            texture,
            rect,
            offset,
            is_alpha_mask: true,
        })
    }
}

/// `None` when the sheet is full.
fn put(
    sheet: &mut FontAtlas,
    picture: &Image,
    images: &mut Assets<Image>,
) -> Option<(AssetId<Image>, Rect)> {
    let mut texture = images.get_mut(&sheet.texture)?;
    let builder = &mut sheet.dynamic_texture_atlas_builder;
    let room = builder.add_texture(&mut sheet.texture_atlas, picture, &mut texture);
    let rect = sheet.texture_atlas.textures[room.ok()?].as_rect();
    Some((sheet.texture.id(), rect))
}
