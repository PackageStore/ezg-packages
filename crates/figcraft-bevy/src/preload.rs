//! Loads a whole export from its manifest, without reading a directory: `wasm32` has none.

use bevy::asset::LoadState;
use bevy::prelude::*;

use crate::asset::{UiManifestAsset, UiManifestSettings};

/// Keeps the trees and images of an export loaded, all of them or those that some roots reach.
#[derive(Resource, Debug, Clone)]
pub struct UiPreloadHandles {
    pub manifest: Handle<UiManifestAsset>,
}

/// Counts files, the manifest included.
#[derive(Debug, Clone, Copy, Default, PartialEq, Eq)]
pub struct UiPreloadProgress {
    pub loaded: usize,
    /// Files that will not come without a retry. The reason is in the log.
    pub failed: usize,
    /// 1 until the manifest is here.
    pub total: usize,
}

impl UiPreloadHandles {
    /// Starts to load what the manifest at `path` lists.
    pub fn load(server: &AssetServer, path: impl Into<String>) -> Self {
        Self {
            manifest: server.load(path.into()),
        }
    }

    /// Starts to load only the screens and components that `roots` name, by name or path, with the
    /// component sets and images they reach. The manifest fails when it does not list one of them.
    ///
    /// Bevy ignores `roots` while another handle keeps this manifest, so name all roots in one call.
    pub fn load_roots<I, S>(server: &AssetServer, path: impl Into<String>, roots: I) -> Self
    where
        I: IntoIterator<Item = S>,
        S: Into<String>,
    {
        let roots: Vec<String> = roots.into_iter().map(Into::into).collect();
        let builder =
            server
                .load_builder()
                .with_settings(move |settings: &mut UiManifestSettings| {
                    settings.roots = Some(roots.clone());
                });
        Self {
            manifest: builder.load(path.into()),
        }
    }

    /// The manifest, then the trees and images it loads once it is here, in no fixed order.
    pub fn handles(&self, manifests: &Assets<UiManifestAsset>) -> Vec<UntypedHandle> {
        let mut handles = vec![self.manifest.clone().untyped()];
        if let Some(export) = manifests.get(&self.manifest) {
            handles.extend(export.trees.values().cloned().map(Handle::untyped));
            handles.extend(export.images.values().cloned().map(Handle::untyped));
        }
        handles
    }

    /// `true` once every file is here. A file that fails keeps it `false` until a retry brings it.
    ///
    /// Bevy's `is_loaded_with_dependencies` stays `false` for good after one failed file.
    pub fn is_ready(&self, server: &AssetServer, manifests: &Assets<UiManifestAsset>) -> bool {
        let progress = self.progress(server, manifests);
        manifests.contains(&self.manifest) && progress.loaded == progress.total
    }

    pub fn progress(
        &self,
        server: &AssetServer,
        manifests: &Assets<UiManifestAsset>,
    ) -> UiPreloadProgress {
        let mut progress = UiPreloadProgress::default();
        for handle in self.handles(manifests) {
            progress.count(server.load_state(&handle));
        }
        progress
    }

    /// Loads every failed file again and returns how many there were. The handles stay the same, so
    /// what is on the screen gets its picture too. Bevy keeps the roots with the manifest's handle.
    pub fn retry_failed(&self, server: &AssetServer, manifests: &Assets<UiManifestAsset>) -> usize {
        let mut failed = self.handles(manifests);
        failed.retain(|handle| server.load_state(handle).is_failed());
        for handle in &failed {
            if let Some(path) = handle.path() {
                let _ = server.load_builder().load_erased(handle.type_id(), path);
            }
        }
        failed.len()
    }
}

impl UiPreloadProgress {
    fn count(&mut self, state: LoadState) {
        self.total += 1;
        match state {
            LoadState::Loaded => self.loaded += 1,
            LoadState::Failed(_) => self.failed += 1,
            LoadState::NotLoaded | LoadState::Loading => {}
        }
    }
}
