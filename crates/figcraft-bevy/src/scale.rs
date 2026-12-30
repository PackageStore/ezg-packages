//! Fits the design frame to the window, and brings the scale to new nodes.

use bevy::app::{Inherited, Propagate};
use bevy::prelude::*;
use bevy::ui::{ComputedUiRenderTargetInfo as Target, DefaultUiCamera};

/// Size of the design frame in its own units.
#[derive(Resource, Debug, Clone, Copy, PartialEq, Deref, DerefMut)]
pub struct DesignFrame(pub Vec2);

/// Scales the UI until the whole design frame just fits the camera that draws it. What is left over
/// lies beside the frame, or between its top and its bottom.
///
/// The camera's viewport is the safe area where the game keeps one.
pub fn fit_design_scale(
    frame: Res<DesignFrame>,
    ui_camera: DefaultUiCamera,
    cameras: Query<&Camera>,
    mut scale: ResMut<UiScale>,
) {
    let camera = ui_camera.get().and_then(|camera| cameras.get(camera).ok());
    let Some(size) = camera.and_then(Camera::logical_viewport_size) else {
        return;
    };
    let fit = (size / frame.0).min_element();
    if fit > 0.0 && fit != scale.0 {
        scale.0 = fit;
    }
}

type NewTarget = (Changed<Inherited<Target>>, Without<Propagate<Target>>);

/// Gives new nodes the scale of this frame. One that joins a node of the last frame starts with the
/// scale of that frame, which Bevy may hand down to all in it after the new one. The next frame puts
/// it right, but Bevy does not measure the texts again.
///
/// Runs after Bevy has set the scale of the roots and before it hands it down.
pub(crate) fn correct_new_nodes(
    mut nodes: Query<(Entity, &mut Inherited<Target>), NewTarget>,
    parents: Query<&ChildOf>,
    roots: Query<&Propagate<Target>>,
) {
    for (node, mut target) in &mut nodes {
        let mut above = parents.iter_ancestors(node);
        if let Some(root) = above.find_map(|above| roots.get(above).ok()) {
            target.set_if_neq(Inherited(root.0));
        }
    }
}
