//! An app that draws into an image on the GPU: no window, one frame at a time.

use std::path::Path;
use std::time::{Duration, Instant};

use bevy::asset::RenderAssetUsages;
use bevy::camera::RenderTarget;
use bevy::log::LogPlugin;
use bevy::prelude::*;
use bevy::render::render_resource::{PipelineCache, PollType, TextureFormat};
use bevy::render::renderer::RenderDevice;
use bevy::render::view::screenshot::{Screenshot, ScreenshotCaptured};
use bevy::render::{RenderApp, RenderPlugin};
use bevy::window::ExitCondition;
use figcraft_bevy::FigCraftUiPlugin;

/// Longest wait for files, shaders or a frame that stands still.
const PATIENCE: Duration = Duration::from_secs(30);

pub struct Offscreen {
    app: App,
    target: Handle<Image>,
}

#[derive(Resource, Default)]
struct Shot(Option<Image>);

impl Offscreen {
    /// Fits `design_frame` to a picture of `size` pixels. Files load from the folder `assets`.
    pub fn new(assets: &Path, size: UVec2, design_frame: Vec2, background: Color) -> Self {
        let mut app = App::new();
        let plugins = DefaultPlugins
            .build()
            .disable::<LogPlugin>()
            .set(AssetPlugin {
                file_path: assets.to_string_lossy().into_owned(),
                ..default()
            })
            .set(WindowPlugin {
                primary_window: None,
                exit_condition: ExitCondition::DontExit,
                ..default()
            })
            .set(RenderPlugin {
                synchronous_pipeline_compilation: true,
                ..default()
            });
        let ui = FigCraftUiPlugin {
            design_frame: Some(design_frame),
        };
        app.add_plugins((plugins, ui))
            .insert_resource(ClearColor(background))
            .init_resource::<Shot>();
        app.finish();
        app.cleanup();

        let mut target =
            Image::new_target_texture(size.x, size.y, TextureFormat::Rgba8UnormSrgb, None);
        target.asset_usage = RenderAssetUsages::RENDER_WORLD;
        let target = app.world_mut().resource_mut::<Assets<Image>>().add(target);
        // Without the marker only a camera of the window draws the UI.
        app.world_mut().spawn((
            Camera2d,
            RenderTarget::Image(target.clone().into()),
            IsDefaultUiCamera,
        ));
        Self { app, target }
    }

    pub fn world(&mut self) -> &mut World {
        self.app.world_mut()
    }

    /// Runs frames until `ready` gives a value.
    pub fn wait_for<T>(
        &mut self,
        what: &str,
        mut ready: impl FnMut(&mut Self) -> Result<Option<T>>,
    ) -> Result<T> {
        let start = Instant::now();
        loop {
            if let Some(value) = ready(self)? {
                return Ok(value);
            }
            if start.elapsed() > PATIENCE {
                return Err(format!("{what}: not there after {PATIENCE:?}").into());
            }
            self.frame()?;
        }
    }

    /// The picture once every shader is compiled and two frames in a row are the same.
    pub fn capture(&mut self) -> Result<Image> {
        let mut last = self.shoot()?;
        self.wait_for("a frame that stands still", |stage| {
            let next = stage.shoot()?;
            let is_still = next.data == last.data && stage.has_all_shaders();
            last = next;
            Ok(is_still.then(|| last.clone()))
        })
    }

    fn shoot(&mut self) -> Result<Image> {
        let target = self.target.clone();
        self.world().spawn(Screenshot::image(target)).observe(
            |shot: On<ScreenshotCaptured>, mut slot: ResMut<Shot>| {
                slot.0 = Some(shot.image.clone())
            },
        );
        self.wait_for("a screenshot", |stage| {
            Ok(stage.world().resource_mut::<Shot>().0.take())
        })
    }

    fn has_all_shaders(&self) -> bool {
        let render = self.app.sub_app(RenderApp).world();
        let mut waiting = render.resource::<PipelineCache>().waiting_pipelines();
        waiting.next().is_none()
    }

    /// One frame, drawn to its end on the GPU.
    fn frame(&mut self) -> Result<()> {
        self.app.update();
        let device = self.app.world().resource::<RenderDevice>().wgpu_device();
        device.poll(PollType::Wait {
            submission_index: None,
            timeout: None,
        })?;
        Ok(())
    }
}
