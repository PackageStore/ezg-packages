//! Pictures that need a shader: those with FigCraft image filters the exporter did not bake into the
//! file, and those in a box that clips with round corners.

use bevy::log::warn;
use bevy::prelude::*;
use bevy::render::render_resource::{AsBindGroup, ShaderType};
use bevy::shader::ShaderRef;
use bevy::ui::widget::NodeImageMode;
use figcraft_bevy_schema::ImageFilterSpec;

use crate::clip::{ClipShape, RoundClip};
use crate::shader::{self, add_shader};

/// Filters the picture of its node. Change the values to tween them, remove it to show the file as
/// it is.
///
/// It takes a picture that stretches over its box. A sliced or tiled one stays as it is.
#[derive(Component, Debug, Clone, Copy, Default, PartialEq, Deref, DerefMut)]
pub struct UiImageFilter(pub ImageFilterSpec);

/// The `ImageNode` of a node that a material draws instead: one with a [`UiImageFilter`], or a
/// picture or a plain colour below a box that clips with round corners. Change its `image`, `color`
/// or `rect` here.
#[derive(Component, Debug, Clone, Deref, DerefMut)]
pub struct Filtered(pub ImageNode);

/// Draws a [`Filtered`] picture.
#[derive(Asset, AsBindGroup, TypePath, Debug, Clone)]
pub struct UiImageFilterMaterial {
    #[uniform(0)]
    uniform: FilterUniform,
    #[texture(1)]
    #[sampler(2)]
    image: Handle<Image>,
}

/// `Filter` in `image_filter.wgsl`. Whole vectors, as WebGL2 wants them.
#[derive(ShaderType, Debug, Clone, Copy, PartialEq)]
struct FilterUniform {
    color: Vec4,
    rect: Vec4,
    grade: Vec4,
    tone: Vec4,
    clip: ClipShape,
}

impl UiImageFilterMaterial {
    fn new(filter: &ImageFilterSpec, clip: ClipShape, picture: &ImageNode) -> Self {
        let rect = picture.rect.unwrap_or_default();
        Self {
            uniform: FilterUniform {
                color: picture.color.to_linear().to_vec4(),
                rect: Vec4::new(rect.min.x, rect.min.y, rect.max.x, rect.max.y),
                grade: Vec4::new(
                    filter.exposure,
                    filter.contrast,
                    filter.saturation,
                    filter.temperature,
                ),
                tone: Vec4::new(filter.tint, filter.highlights, filter.shadows, 0.0),
                clip,
            },
            image: picture.image.clone(),
        }
    }
}

impl UiMaterial for UiImageFilterMaterial {
    fn fragment_shader() -> ShaderRef {
        shader::IMAGE_FILTER.into()
    }
}

pub(crate) fn plugin(app: &mut App) {
    let source = concat!(
        include_str!("rounded_box.wgsl"),
        include_str!("image_filter.wgsl")
    );
    add_shader(app, &shader::IMAGE_FILTER, "image_filter.wgsl", source);
    app.add_plugins(UiMaterialPlugin::<UiImageFilterMaterial>::default());
}

type Material = MaterialNode<UiImageFilterMaterial>;
type NewlyFiltered = (
    Or<(With<UiImageFilter>, With<RoundClip>)>,
    Or<(Added<UiImageFilter>, Added<RoundClip>, Added<ImageNode>)>,
);
type Freed = (Without<UiImageFilter>, Without<RoundClip>);
type Look = (
    Entity,
    &'static Filtered,
    Option<&'static UiImageFilter>,
    Option<&'static RoundClip>,
    Option<&'static Material>,
);
type LookChanged = Or<(
    Changed<Filtered>,
    Changed<UiImageFilter>,
    Changed<RoundClip>,
)>;

/// Hands the picture of a node to the material, and back when nothing asks for it any more.
pub(crate) fn swap_pictures(
    mut commands: Commands,
    plain: Query<(Entity, &ImageNode), NewlyFiltered>,
    freed: Query<(Entity, &Filtered), Freed>,
) {
    for (entity, picture) in &plain {
        let whole = matches!(
            picture.image_mode,
            NodeImageMode::Auto | NodeImageMode::Stretch
        );
        if !whole {
            warn!("{entity}: a sliced or tiled picture shows no filter, bake it into the file");
            continue;
        }
        let filtered = Filtered(picture.clone());
        commands
            .entity(entity)
            .remove::<ImageNode>()
            .insert(filtered);
    }
    for (entity, filtered) in &freed {
        let picture = filtered.0.clone();
        let mut entity = commands.entity(entity);
        entity.remove::<(Filtered, Material)>().insert(picture);
    }
}

pub(crate) fn write_materials(
    mut commands: Commands,
    mut materials: ResMut<Assets<UiImageFilterMaterial>>,
    mut unfiltered: RemovedComponents<UiImageFilter>,
    changed: Query<Entity, LookChanged>,
    looks: Query<Look>,
) {
    let all = changed.iter().chain(unfiltered.read());
    for (entity, picture, filter, clip, node) in all.filter_map(|it| looks.get(it).ok()) {
        let filter = filter.copied().unwrap_or_default();
        let clip = clip.map(|clip| clip.shape).unwrap_or_default();
        let new = UiImageFilterMaterial::new(&filter, clip, picture);
        if let Some(mut material) = node.and_then(|node| materials.get_mut(&node.0)) {
            *material = new;
            continue;
        }
        let node = MaterialNode(materials.add(new));
        commands.entity(entity).insert(node);
    }
}
