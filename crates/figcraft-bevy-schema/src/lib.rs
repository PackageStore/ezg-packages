//! Engine-free IR shared by the FigCraft exporter and the Bevy runtime.
//!
//! Field names are snake_case and enum values camelCase, as in a `.figcraft` document.

mod color;
mod image_filter;
mod layout;
mod manifest;
mod node;
mod paint;
mod path;
mod tokens;
mod variant;

pub use color::*;
pub use image_filter::*;
pub use layout::*;
pub use manifest::*;
pub use node::*;
pub use paint::*;
pub use path::*;
pub use tokens::*;
pub use variant::*;

pub(crate) fn is_default<T: Default + PartialEq>(value: &T) -> bool {
    *value == T::default()
}

/// Default of a flag that is on in most nodes, and so is written only where it is off.
pub(crate) fn on() -> bool {
    true
}

pub(crate) fn is_on(flag: &bool) -> bool {
    *flag
}
