//! Groups that fade as one. Bevy fades every node on its own, so what a node covers would show
//! through it. `layer_pass` draws such a group in a picture, and the group shows that.

use bevy::camera::{Hdr, RenderTarget};
use bevy::prelude::*;
use bevy::render::render_resource::{AsBindGroup, TextureFormat};
use bevy::render::sync_world::SyncToRenderWorld;
use bevy::shader::ShaderRef;
use bevy::ui::{
    ComputedNode, ComputedUiRenderTargetInfo, ComputedUiTargetCamera, UiGlobalTransform,
};

use crate::shader::{self, add_shader};

/// Pictures grow by this many pixels, so that a group that moves or grows seldom needs a new one.
const STEP: f32 = 64.0;

/// Fades a node and all that is in it as one picture.
#[derive(Component, Debug, Clone)]
#[require(SyncToRenderWorld)]
pub(crate) struct Layer {
    /// White, as opaque as the group.
    pub ink: Color,
    /// Brightness of what the group stands on, where its density is exact.
    ground: f32,
    /// Whole pixels of the screen that the group draws on.
    pub bounds: Rect,
    /// The node and all that is in it.
    pub members: Vec<Entity>,
    /// How many layers it is in.
    pub depth: usize,
    pub picture: Handle<Image>,
    /// That of the camera.
    pub format: TextureFormat,
    size: UVec2,
}

impl Layer {
    pub fn new(opacity: f32, ground: f32) -> Self {
        Self {
            ink: Color::WHITE.with_alpha(opacity),
            ground,
            bounds: Rect::default(),
            members: Vec::new(),
            depth: 0,
            picture: Handle::default(),
            format: TextureFormat::Rgba8UnormSrgb,
            size: UVec2::ZERO,
        }
    }

    pub fn size(&self) -> UVec2 {
        self.size
    }

    /// Whether the picture has to be a new one, to hold the bounds in `format`.
    fn outgrow(&mut self, format: TextureFormat) -> bool {
        // Beyond one edge of the screen, the bounds keep the length of their other side.
        let bounds = if self.bounds.is_empty() {
            Vec2::ZERO
        } else {
            self.bounds.size()
        };
        let wanted = (bounds / STEP).ceil() * STEP;
        let size = self.size.max(wanted.as_uvec2());
        if size == self.size && format == self.format {
            return false;
        }
        (self.size, self.format) = (size, format);
        size.x > 0 && size.y > 0
    }
}

#[derive(Asset, AsBindGroup, TypePath, Debug, Clone)]
pub(crate) struct LayerMaterial {
    #[uniform(0)]
    ink: LinearRgba,
    #[uniform(0)]
    ground: f32,
    #[texture(1)]
    picture: Handle<Image>,
}

impl UiMaterial for LayerMaterial {
    fn fragment_shader() -> ShaderRef {
        shader::LAYER.into()
    }
}

pub(crate) fn plugin(app: &mut App) {
    let source = concat!(include_str!("rounded_box.wgsl"), include_str!("layer.wgsl"));
    add_shader(app, &shader::LAYER, "layer.wgsl", source);
    app.add_plugins(UiMaterialPlugin::<LayerMaterial>::default());
}

type Drawn = (
    &'static ComputedNode,
    &'static UiGlobalTransform,
    &'static InheritedVisibility,
    Option<&'static BoxShadow>,
    Option<&'static TextShadow>,
);

/// Finds what the layers draw, and where. Runs after the layout.
pub(crate) fn measure(
    mut layers: Query<(Entity, &mut Layer, &ComputedUiRenderTargetInfo)>,
    is_layer: Query<(), With<Layer>>,
    parents: Query<&ChildOf>,
    children: Query<&Children>,
    drawn: Query<Drawn>,
) {
    for (entity, mut layer, target) in &mut layers {
        let layer = layer.bypass_change_detection();
        layer.depth = parents
            .iter_ancestors(entity)
            .filter(|it| is_layer.contains(*it))
            .count();
        layer.members.clear();
        layer.members.push(entity);
        layer.members.extend(children.iter_descendants(entity));
        let screen = Rect::from_corners(Vec2::ZERO, target.physical_size().as_vec2());
        let boxes = layer.members.iter().filter_map(|it| drawn.get(*it).ok());
        let all = boxes.filter_map(reach).reduce(|all, it| all.union(it));
        let all = all.unwrap_or_default().intersect(screen);
        layer.bounds = Rect::from_corners(all.min.floor(), all.max.ceil());
    }
}

/// The pixels a node may draw on.
fn reach(
    (node, at, is_visible, box_shadow, text_shadow): (
        &ComputedNode,
        &UiGlobalTransform,
        &InheritedVisibility,
        Option<&BoxShadow>,
        Option<&TextShadow>,
    ),
) -> Option<Rect> {
    if node.is_empty() || !is_visible.get() {
        return None;
    }
    let scale = node.inverse_scale_factor().recip();
    let pixels = |length: Val| match length {
        Val::Px(length) => length.abs() * scale,
        _ => 0.0,
    };
    let thrown = box_shadow.into_iter().flat_map(|it| &it.0).map(|shadow| {
        let offset = pixels(shadow.x_offset).max(pixels(shadow.y_offset));
        offset + pixels(shadow.spread_radius) + pixels(shadow.blur_radius)
    });
    let below = text_shadow.map_or(0.0, |it| it.offset.abs().max_element() * scale);
    let outline = node.outline_width() + node.outline_offset();
    let half = 0.5 * node.size() + thrown.fold(below.max(outline), f32::max);
    let half = at.matrix2.x_axis.abs() * half.x + at.matrix2.y_axis.abs() * half.y;
    Some(Rect::from_center_half_size(at.translation, half))
}

type Shown = (
    Entity,
    &'static mut Layer,
    &'static ComputedUiTargetCamera,
    Option<&'static MaterialNode<LayerMaterial>>,
);
type Cameras<'w, 's> = Query<'w, 's, (Has<Hdr>, &'static RenderTarget)>;

/// Gives every layer that shows a picture that is large enough.
pub(crate) fn write_materials(
    mut commands: Commands,
    mut images: ResMut<Assets<Image>>,
    mut materials: ResMut<Assets<LayerMaterial>>,
    cameras: Cameras,
    mut layers: Query<Shown>,
) {
    for (entity, mut layer, camera, node) in &mut layers {
        let is_changed = layer.is_changed();
        let layer = layer.bypass_change_detection();
        let is_new = layer.outgrow(format_of(camera, &cameras, &images));
        if is_new {
            let UVec2 { x, y } = layer.size;
            let picture = Image::new_target_texture(x, y, layer.format, None);
            layer.picture = images.add(picture);
        }
        if layer.size.x == 0 || layer.size.y == 0 || !(is_new || is_changed) {
            continue;
        }
        let new = LayerMaterial {
            ink: layer.ink.to_linear(),
            ground: layer.ground,
            picture: layer.picture.clone(),
        };
        if let Some(mut material) = node.and_then(|node| materials.get_mut(&node.0)) {
            *material = new;
            continue;
        }
        let node = MaterialNode(materials.add(new));
        commands.entity(entity).insert(node);
    }
}

/// The format in which Bevy lets `camera` draw. The pipelines of its nodes draw in no other.
fn format_of(
    camera: &ComputedUiTargetCamera,
    cameras: &Cameras,
    images: &Assets<Image>,
) -> TextureFormat {
    let window = TextureFormat::Rgba8UnormSrgb;
    let (is_hdr, target) = match camera.get().and_then(|it| cameras.get(it).ok()) {
        Some(camera) => camera,
        None => return window,
    };
    if is_hdr {
        return TextureFormat::Rgba16Float;
    }
    let RenderTarget::Image(target) = target else {
        return window;
    };
    images.get(&target.handle).map_or(window, |image| {
        let view = image.texture_view_descriptor.as_ref();
        let format = view.and_then(|view| view.format);
        format.unwrap_or(image.texture_descriptor.format)
    })
}
