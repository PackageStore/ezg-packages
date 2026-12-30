//! The shaders of the crate. One file cannot import another and still run in a test on the CPU, so
//! what they share is joined in front of each.

use bevy::asset::uuid_handle;
use bevy::prelude::*;

pub(crate) const IMAGE_FILTER: Handle<Shader> =
    uuid_handle!("6f0e2b1c-4d0b-4c39-9a53-3b1f3e0c7a51");
pub(crate) const SHADOW: Handle<Shader> = uuid_handle!("d2c7b8f4-91c6-4a0e-8a6e-5e7f0a94c1d3");
pub(crate) const INNER_SHADOW: Handle<Shader> =
    uuid_handle!("7c1d9e42-3f86-4b5a-a0d7-c85e21f6b934");
pub(crate) const LAYER: Handle<Shader> = uuid_handle!("0b9a6f5e-2d47-4e0c-b1f8-64c3a7d92e15");
pub(crate) const ARC: Handle<Shader> = uuid_handle!("a47d3c18-6b52-4f8e-9c07-2e91d5b8f3a6");
pub(crate) const STROKE: Handle<Shader> = uuid_handle!("1b6a8bf7-6c24-45f8-be60-77174e60d4cc");

pub(crate) fn add_shader(app: &mut App, handle: &Handle<Shader>, name: &str, source: &'static str) {
    let shader = Shader::from_wgsl(source, format!("figcraft_bevy/{name}"));
    let mut shaders = app.world_mut().resource_mut::<Assets<Shader>>();
    if let Err(error) = shaders.insert(handle.id(), shader) {
        error!("{name}: {error}");
    }
}
