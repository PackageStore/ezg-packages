//! Smaller copies of the pictures that are drawn smaller than their file, for the GPU to pick from.
//! Without them it reads only a few of the texels below each pixel, and the picture looks harsh.

mod chain;

use std::mem::take;

use bevy::image::{ImageFilterMode, ImageSampler, ImageSamplerDescriptor};
use bevy::platform::collections::{HashMap, HashSet};
use bevy::prelude::*;
use bevy::render::render_resource::{TextureDimension, TextureFormat, TextureUsages};
use bevy::tasks::ComputeTaskPool;
use bevy::ui::widget::NodeImageMode;
use bevy::ui::{ComputedNode, UiGlobalTransform};

use crate::picture::{PictureMut, UiPictureLayers};

/// The GPU writes to these, and to their first level only.
const DRAWN_ON: TextureUsages =
    TextureUsages::RENDER_ATTACHMENT.union(TextureUsages::STORAGE_BINDING);

/// How many texels of a file a pixel may cover before some are missed. The GPU reads two each way. A
/// little more leaves the vectors as they are that the exporter draws twice as large.
const REACH: f32 = 2.05;

/// The images that got their levels here, and whether the event of that is still to come.
#[derive(Default)]
pub(crate) struct Made(HashMap<AssetId<Image>, bool>);

type Placed = (
    &'static ComputedNode,
    &'static UiGlobalTransform,
    PictureMut,
);

/// Runs after the layout, which says how large a picture is drawn, and before `write_materials`: a
/// material keeps the old texture of an image until it is written again.
pub(crate) fn give_levels(
    mut made: Local<Made>,
    mut events: MessageReader<AssetEvent<Image>>,
    mut images: ResMut<Assets<Image>>,
    layers: Query<&UiPictureLayers>,
    mut pictures: Query<Placed>,
) {
    made.forget_painted(&mut events, &mut images);
    let shown = layers.iter().flat_map(|it| pictures.iter_many(&it.0));
    let harsh = shown.filter_map(|placed| {
        let (node, place, (plain, filtered)) = placed.ok()?;
        let picture = plain.or(filtered.map(|filtered| &filtered.0))?;
        let image = images.get(&picture.image)?;
        let is_harsh = can_shrink(image) && is_harsh(image, picture, node, place);
        is_harsh.then(|| picture.image.id())
    });
    let harsh: HashSet<_> = harsh.collect();
    if harsh.is_empty() {
        return;
    }
    made.add(&harsh, &mut images);
    for (.., (_, filtered)) in &mut pictures {
        if let Some(mut filtered) = filtered.filter(|it| harsh.contains(&it.image.id())) {
            filtered.set_changed();
        }
    }
}

/// Whether pixels of the node lie further apart than the GPU reads.
fn is_harsh(
    image: &Image,
    picture: &ImageNode,
    node: &ComputedNode,
    place: &UiGlobalTransform,
) -> bool {
    // The edges of the others are not shrunk as much as their middle, and would blur.
    let is_whole = matches!(
        picture.image_mode,
        NodeImageMode::Auto | NodeImageMode::Stretch
    );
    let part = picture.rect.map_or(image.size_f32(), |rect| rect.size());
    let (scale, ..) = place.to_scale_angle_translation();
    let drawn = node.size() * scale.abs();
    is_whole && drawn.min_element() > 0.0 && (drawn * REACH).cmplt(part).any()
}

/// Not when it has its levels, or cannot get them here.
fn can_shrink(image: &Image) -> bool {
    let texture = &image.texture_descriptor;
    let is_known = matches!(
        texture.format,
        TextureFormat::Rgba8UnormSrgb | TextureFormat::Rgba8Unorm
    );
    is_known
        && texture.dimension == TextureDimension::D2
        && texture.size.depth_or_array_layers == 1
        && texture.sample_count == 1
        && texture.mip_level_count == 1
        && !texture.usage.intersects(DRAWN_ON)
        && image.size() != UVec2::ONE
        && has_one_level(image)
}

/// By the length of its data, which the render world may have taken.
fn has_one_level(image: &Image) -> bool {
    let held = image.data.as_ref().map(Vec::len);
    held == Some(chain::bytes(image.size()))
}

impl Made {
    fn add(&mut self, ids: &HashSet<AssetId<Image>>, images: &mut Assets<Image>) {
        let taken = ids.iter().filter_map(|id| {
            let image = images.get_mut(*id)?.into_inner();
            Some((*id, image.size(), image.data.take()?))
        });
        let mut taken: Vec<_> = taken.collect();
        ComputeTaskPool::get().scope(|scope| {
            for (_, size, data) in &mut taken {
                scope.spawn(async { chain::extend(data, *size) });
            }
        });
        for (id, .., data) in taken {
            if let Some(image) = images.get_mut_untracked(id) {
                set_levels(image, data);
                self.0.insert(id, true);
            }
        }
    }

    /// Takes the levels from the images that the game painted since. They show what was there
    /// before, and where the new data has one level only, Bevy would look for the others behind it.
    fn forget_painted(
        &mut self,
        events: &mut MessageReader<AssetEvent<Image>>,
        images: &mut Assets<Image>,
    ) {
        for event in events.read() {
            match event {
                AssetEvent::Modified { id } if self.0.get_mut(id).is_some_and(|own| !take(own)) => {
                    self.forget(*id, images);
                }
                AssetEvent::Unused { id } => {
                    self.0.remove(id);
                }
                _ => {}
            }
        }
        let is_new = |id: &AssetId<Image>| images.get(*id).is_some_and(has_one_level);
        let new: Vec<_> = self.0.keys().copied().filter(is_new).collect();
        for id in new {
            self.forget(id, images);
        }
    }

    /// The game has sent the event that uploads the image.
    fn forget(&mut self, id: AssetId<Image>, images: &mut Assets<Image>) {
        self.0.remove(&id);
        if let Some(image) = images.get_mut_untracked(id) {
            image.texture_descriptor.mip_level_count = 1;
            let first = chain::bytes(image.size());
            image.data.iter_mut().for_each(|data| data.truncate(first));
        }
    }
}

fn set_levels(image: &mut Image, data: Vec<u8>) {
    image.data = Some(data);
    let levels = chain::count(image.size());
    let texture = &mut image.texture_descriptor;
    texture.mip_level_count = levels;
    // With it Bevy writes an image that changes over the old one, but only the first level.
    texture.usage.remove(TextureUsages::COPY_DST);
    match &mut image.sampler {
        ImageSampler::Descriptor(sampler) => _ = sampler.set_filter(ImageFilterMode::Linear),
        sampler => *sampler = ImageSampler::Descriptor(ImageSamplerDescriptor::linear()),
    }
}
