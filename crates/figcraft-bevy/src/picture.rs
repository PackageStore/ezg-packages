//! Pictures on nodes: how a texture fills its box.

mod room;

use std::mem;

use bevy::ecs::entity::{EntityHashMap, EntityHashSet};
use bevy::ecs::lifecycle::HookContext;
use bevy::ecs::system::SystemParam;
use bevy::ecs::world::DeferredWorld;
use bevy::prelude::*;
use bevy::sprite::{BorderRect, TextureSlicer};
use bevy::ui::widget::NodeImageMode;
use bevy::ui::{ComputedNode, VisualBox};
use figcraft_bevy_schema::{ImageScaleMode, NineSliceSpec};

pub(crate) use self::room::Room;
use self::room::resize;
use crate::filter::Filtered;

/// The part of the texture a picture shows. It depends on the size of the texture, which is known
/// only once the file is here.
#[derive(Component, Debug, Clone, Copy, PartialEq)]
pub enum UiPictureFit {
    /// Fills the box and loses what sticks out.
    Cover,
    /// Stands whole in the middle of a box of this width per height.
    Contain { aspect: f32 },
    /// `crop_transform` of the fill. A turned crop is shown upright.
    Crop([f32; 6]),
}

const WHOLE: [f32; 6] = [1.0, 0.0, 0.0, 1.0, 0.0, 0.0];

impl UiPictureFit {
    /// `None` when the whole texture fills the box.
    pub(crate) fn of(mode: ImageScaleMode, crop: Option<[f32; 6]>, size: Vec2) -> Option<Self> {
        match mode {
            ImageScaleMode::Fill => Some(Self::Cover),
            ImageScaleMode::Fit => Some(Self::Contain {
                aspect: size.x / size.y,
            }),
            ImageScaleMode::Crop => crop.filter(|crop| *crop != WHOLE).map(Self::Crop),
            ImageScaleMode::Tile => None,
        }
    }
}

pub(crate) fn picture(image: Handle<Image>, color: Color, image_mode: NodeImageMode) -> ImageNode {
    ImageNode {
        image,
        color,
        image_mode,
        visual_box: VisualBox::BorderBox,
        ..default()
    }
}

pub(crate) fn mode(scale: ImageScaleMode, tile_scale: f32) -> NodeImageMode {
    match scale {
        ImageScaleMode::Tile => NodeImageMode::Tiled {
            tile_x: true,
            tile_y: true,
            stretch_value: tile_scale,
        },
        _ => NodeImageMode::Stretch,
    }
}

pub(crate) fn sliced(slice: &NineSliceSpec) -> NodeImageMode {
    let [left, top, right, bottom] = slice.border;
    NodeImageMode::Sliced(TextureSlicer {
        border: BorderRect {
            min_inset: Vec2::new(left, top),
            max_inset: Vec2::new(right, bottom),
        },
        max_corner_scale: slice.max_corner_scale,
        ..default()
    })
}

/// A picture of the game for a node.
#[derive(Debug, Clone, PartialEq)]
pub(crate) struct GivenPicture {
    pub image: Handle<Image>,
    /// Whether it stands whole in its [`Room`], or else fills the node.
    pub is_whole: bool,
}

/// The nodes that draw the pictures of a node: itself, or those that lie under its children.
#[derive(Component, Debug, Clone)]
#[require(UiPictureRoom)]
#[component(on_remove = fill_again)]
pub(crate) struct UiPictureLayers(pub Vec<Entity>);

/// Where the pictures of a node stand whole.
#[derive(Component, Debug, Clone, Default)]
pub(crate) struct UiPictureRoom {
    /// `None` when they fill the node.
    room: Option<Room>,
    /// The nodes that draw them, from when they filled it.
    filling: EntityHashMap<Node>,
}

impl UiPictureRoom {
    pub fn new(room: Room) -> Self {
        Self {
            room: Some(room),
            ..default()
        }
    }
}

type Rooms = (&'static UiPictureLayers, &'static UiPictureRoom);
type RoomsMut = (&'static UiPictureLayers, &'static mut UiPictureRoom);

/// The nodes whose pictures stand whole in a room.
fn whole(rooms: Query<Rooms>) -> EntityHashSet {
    let rooms = rooms.iter().filter(|(_, it)| it.room.is_some());
    rooms.flat_map(|(layers, _)| &layers.0).copied().collect()
}

/// A node that loses its pictures to other content has its own size again.
fn fill_again(mut world: DeferredWorld, HookContext { entity, .. }: HookContext) {
    let Some(mut room) = world.get_mut::<UiPictureRoom>(entity) else {
        return;
    };
    for (picture, filling) in mem::take(&mut *room).filling {
        if let Some(node) = world.get_mut::<Node>(picture) {
            resize(node, &filling);
        }
    }
}

/// What [`SpawnedUi::set_bound_picture`](crate::SpawnedUi::set_bound_picture) and
/// [`SpawnedUi::set_bound_picture_contained`](crate::SpawnedUi::set_bound_picture_contained) write
/// to. A system may hold it next to queries that write [`Node`], [`UiText`](crate::UiText) and
/// [`UiVariantState`](crate::UiVariantState).
#[derive(SystemParam)]
pub struct UiPictures<'w, 's> {
    rooms: Query<'w, 's, RoomsMut>,
    pictures: Query<'w, 's, PictureMut>,
}

impl UiPictures<'_, '_> {
    /// `image` stands whole in `room`, or else fills `node`. `false` when that shows no picture.
    pub(crate) fn show(&mut self, node: Entity, image: &Handle<Image>, room: Option<Room>) -> bool {
        let Ok((UiPictureLayers(layers), mut known)) = self.rooms.get_mut(node) else {
            return false;
        };
        let has_moved = known.room != room;
        if has_moved {
            known.room = room;
        }
        let mut pictures = self.pictures.iter_many_mut(layers);
        while let Some(found) = pictures.fetch_next() {
            let Ok((plain, filtered)) = found else {
                continue;
            };
            let filtered = filtered.map(|filtered| filtered.map_unchanged(|it| &mut it.0));
            let Some(mut picture) = plain.or(filtered) else {
                continue;
            };
            if has_moved || picture.image != *image {
                picture.image = image.clone();
                // The part of the old texture. `cut` finds the one of the new.
                picture.rect = None;
            }
        }
        true
    }
}

type Picture = AnyOf<(&'static ImageNode, &'static Filtered)>;
pub(crate) type PictureMut = AnyOf<(&'static mut ImageNode, &'static mut Filtered)>;

/// Runs before the layout, which places a picture that stands whole in its box.
pub(crate) fn contain(
    images: Res<Assets<Image>>,
    mut rooms: Query<RoomsMut>,
    mut pictures: Query<(Entity, Option<&UiPictureFit>, &mut Node, Picture)>,
) {
    let texture_of = |(plain, filtered): (Option<&ImageNode>, Option<&Filtered>)| {
        let picture = plain.or(filtered.map(|filtered| &filtered.0))?;
        images.get(&picture.image).map(Image::size_f32)
    };
    for (UiPictureLayers(layers), mut known) in &mut rooms {
        let Some(room) = known.room else {
            for (picture, filling) in mem::take(&mut known.filling) {
                if let Ok((_, _, node, _)) = pictures.get_mut(picture) {
                    resize(node, &filling);
                }
            }
            continue;
        };
        for picture in layers {
            let Ok((_, _, node, shown)) = pictures.get_mut(*picture) else {
                continue;
            };
            let filling = known.filling.entry(*picture);
            let filling = filling.or_insert_with(|| node.clone());
            if let Some(texture) = texture_of(shown) {
                resize(node, &room.hold(texture, filling));
            }
        }
    }
    let whole = whole(rooms.as_readonly());
    for (entity, fit, mut node, picture) in &mut pictures {
        let Some(UiPictureFit::Contain { aspect }) = fit else {
            continue;
        };
        let Some(texture) = texture_of(picture).filter(|_| !whole.contains(&entity)) else {
            continue;
        };
        let share = texture.x / texture.y / aspect;
        let width = percent(100.0 * share.min(1.0));
        let height = percent(100.0 / share.max(1.0));
        if (node.width, node.height) != (width, height) {
            (node.width, node.height) = (width, height);
        }
    }
}

/// Runs after the layout, which gives the box its size.
pub(crate) fn cut(
    images: Res<Assets<Image>>,
    rooms: Query<Rooms>,
    mut pictures: Query<(Entity, &UiPictureFit, &ComputedNode, PictureMut)>,
) {
    let whole = whole(rooms);
    for (entity, fit, computed, (plain, filtered)) in &mut pictures {
        if whole.contains(&entity) {
            continue;
        }
        let filtered = filtered.map(|filtered| filtered.map_unchanged(|it| &mut it.0));
        let Some(mut picture) = plain.or(filtered) else {
            continue;
        };
        let Some(texture) = images.get(&picture.image).map(Image::size_f32) else {
            continue;
        };
        let rect = match *fit {
            UiPictureFit::Cover => cover(texture, computed.size()),
            UiPictureFit::Crop(crop) => cropped(texture, crop),
            UiPictureFit::Contain { .. } => continue,
        };
        if picture.rect != Some(rect) {
            picture.rect = Some(rect);
        }
    }
}

/// The middle part of the texture with the shape of the box.
fn cover(texture: Vec2, size: Vec2) -> Rect {
    if size.min_element() <= 0.0 {
        return Rect::from_corners(Vec2::ZERO, texture);
    }
    let part = size * (texture / size).min_element();
    Rect::from_center_size(texture * 0.5, part)
}

fn cropped(texture: Vec2, [width, _, _, height, x, y]: [f32; 6]) -> Rect {
    let corner = Vec2::new(x, y);
    Rect::from_corners(
        corner * texture,
        (corner + Vec2::new(width, height)) * texture,
    )
}
