//! Files of an export that Bevy loads without being told what they are, as `load_folder` does.
//!
//! Bevy goes by the extension, which is `ui.json` for all of them, and one file it cannot read fails
//! the whole folder.

use std::ffi::OsStr;

use bevy::asset::io::Reader;
use bevy::asset::{AssetLoader, LoadContext};
use bevy::prelude::*;
use figcraft_bevy_schema::{MANIFEST, TOKENS};

use crate::asset::{UiManifestAsset, UiTreeAsset};

/// Has loaded with its dependencies when the tree or the manifest in the file has.
#[derive(Asset, TypePath, Debug)]
pub(crate) struct UntypedUiAsset {
    /// `None` for the tokens, which the game has as Rust constants.
    #[dependency]
    typed: Option<UntypedHandle>,
}

/// The one loader with the extension. A load that names its asset goes by the type.
#[derive(Default, TypePath)]
pub(crate) struct UntypedUiLoader;

impl AssetLoader for UntypedUiLoader {
    type Asset = UntypedUiAsset;
    type Settings = ();
    type Error = BevyError;

    async fn load(
        &self,
        _: &mut dyn Reader,
        _: &(),
        context: &mut LoadContext<'_>,
    ) -> Result<UntypedUiAsset, BevyError> {
        let path = context.path().clone();
        let name = path.path().file_name().and_then(OsStr::to_str);
        let typed = match name {
            Some(TOKENS) => None,
            Some(MANIFEST) => Some(context.load::<UiManifestAsset>(path).untyped()),
            _ => Some(context.load::<UiTreeAsset>(path).untyped()),
        };
        Ok(UntypedUiAsset { typed })
    }

    fn extensions(&self) -> &[&str] {
        &["ui.json"]
    }
}
