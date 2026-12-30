//! The picture of the design that a capture is held against.

use std::fs;
use std::path::{Path, PathBuf};
use std::process::Command;

use anyhow::{Context, Result, ensure};
use image::RgbaImage;
use serde_json::json;

use super::Region;
use super::unshown::Unshown;
use crate::archive::FigCraftArchive;
use crate::files::write;
use crate::mcp::figcraft_cli;
use crate::raw::{NodeId, RawDocument};
use crate::resolve::Layer;

/// Parts of a pixel that count: a finer one is noise of the numbers.
const STEPS: f64 = 100.0;

/// A layer of a design file. The file stays as it is.
pub struct DesignLayer {
    file: PathBuf,
    layer: Layer,
}

impl DesignLayer {
    /// `layer` is an id, or a name that only one layer has.
    pub fn open(file: &Path, layer: &str) -> Result<Self> {
        let file = file
            .canonicalize()
            .with_context(|| format!("cannot find {}", file.display()))?;
        let document = FigCraftArchive::open(&file)?.document;
        let layer = document.layer_tree(find(&document, layer)?)?;
        Ok(Self { file, layer })
    }

    /// Draws it with `figcraft-cli`, `width` pixels wide and cut at its box, without what the game does not show of it.
    /// A bare root leaves out its own paint too, as `spawn_ui_overlay` does.
    pub fn draw(&self, width: u32, is_root_bare: bool) -> Result<RgbaImage> {
        self.draw_without(&Unshown::of(&self.layer, is_root_bare), width)
    }

    /// As `draw`, but shows only `part`, a layer in this one, where it stands in the whole.
    pub fn draw_alone(&self, part: &str, width: u32, is_root_bare: bool) -> Result<RgbaImage> {
        let mut unshown = Unshown::of(&self.layer, is_root_bare);
        unshown.leave_only(self.part(part)?.node.id, &self.layer);
        self.draw_without(&unshown, width)
    }

    fn draw_without(&self, unshown: &Unshown, width: u32) -> Result<RgbaImage> {
        let folder = tempfile::tempdir()?;
        let root = folder.path().canonicalize()?;
        let picture = root.join("design.png");
        let mut steps = unshown.steps();
        steps.push(json!({"command": "file.export", "params": {
            "ids": [self.layer.node.id], "format": "png", "scale": self.scale(width), "includeBoundingBox": true,
            "path": picture,
        }}));
        let script = root.join("steps.json");
        write(&script, json!(steps).to_string().as_bytes())?;
        let answer = Command::new(figcraft_cli())
            .arg("run")
            .arg(&script)
            .arg("--in")
            .arg(&self.file)
            .arg("--automation-read-root")
            .arg(self.file.parent().context("the file has no folder")?)
            .arg("--automation-write-root")
            .arg(&root)
            .output()
            .context("the design needs figcraft-cli to draw it: is it installed?")?;
        ensure!(
            answer.status.success(),
            "figcraft-cli did not draw `{}`: {}{}",
            self.layer.node.name(),
            String::from_utf8_lossy(&answer.stdout),
            String::from_utf8_lossy(&answer.stderr).trim()
        );
        Ok(image::load_from_memory(&fs::read(&picture)?)?.into_rgba8())
    }

    /// The pixels that `part`, a layer in this one, covers in a picture `width` pixels wide.
    pub fn region_of(&self, part: &str, width: u32) -> Result<Region> {
        let frame = &self.layer.bounds;
        let shown = self.part(part)?.bounds.cut_to(frame);
        ensure!(
            shown.short_side() > 0.0,
            "`{part}` does not stand in `{}`",
            self.layer.node.name()
        );
        let scale = self.scale(width);
        let pixels = |length: f64| (length * scale * STEPS).round() / STEPS;
        let start = |from: f64, to: f64| pixels(to - from).floor() as u32;
        let end = |from: f64, to: f64| pixels(to - from).ceil() as u32;
        let (x, y) = (start(frame.left, shown.left), start(frame.top, shown.top));
        Ok(Region {
            x,
            y,
            width: end(frame.left, shown.right) - x,
            height: end(frame.top, shown.bottom) - y,
        })
    }

    /// `part` is an id, or a name that only one layer in this one has.
    fn part(&self, part: &str) -> Result<&Layer> {
        let mut found = Vec::new();
        let id = part.parse::<NodeId>().ok();
        let is_it = |layer: &Layer| match id {
            Some(id) => layer.node.id == id,
            None => layer.node.name() == part,
        };
        add_where(&self.layer, &is_it, &mut found);
        let name = self.layer.node.name();
        ensure!(!found.is_empty(), "no layer in `{name}` is `{part}`");
        ensure!(
            found.len() == 1,
            "more than one layer in `{name}` is named `{part}`: give its id, the *.ui.json has it"
        );
        Ok(found[0])
    }

    fn scale(&self, width: u32) -> f64 {
        f64::from(width) / self.layer.node.size()[0]
    }
}

fn find(document: &RawDocument, layer: &str) -> Result<NodeId> {
    if let Ok(id) = layer.parse() {
        return Ok(id);
    }
    let named = document.nodes.iter();
    let mut named = named.filter(|(_, node)| node.name.as_deref() == Some(layer));
    let (id, _) = named
        .next()
        .with_context(|| format!("no layer is named `{layer}`"))?;
    ensure!(
        named.next().is_none(),
        "more than one layer is named `{layer}`: give its id, the *.ui.json has it"
    );
    Ok(*id)
}

fn add_where<'a>(layer: &'a Layer, is_it: &impl Fn(&Layer) -> bool, found: &mut Vec<&'a Layer>) {
    if is_it(layer) {
        found.push(layer);
    }
    for child in &layer.children {
        add_where(child, is_it, found);
    }
}
