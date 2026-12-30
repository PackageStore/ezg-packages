//! Shapes that no UI node can be: vectors, ovals, and arcs that are more than one colour. FigCraft draws them, all on one
//! sheet.

use std::collections::BTreeMap;
use std::f64::consts::TAU;
use std::fs::File;
use std::io::Write;
use std::path::Path;
use std::process::Command;

use anyhow::{Context, Result, ensure};
use figcraft_bevy_schema::ArcSpec;
use serde_json::{Map, Value, json};
use zip::write::SimpleFileOptions;
use zip::{CompressionMethod, ZipWriter};

use crate::archive::{FORMAT, VERSION};
use crate::files::sha256_hex;
use crate::mcp::figcraft_cli;
use crate::raw::{RawColor, RawDocument, RawFill, RawNode};
use crate::resolve::Layer;

/// Pixels per design unit, unless that makes a side longer than `MAX_SIDE`.
const SCALE: f64 = 2.0;
/// Every WebGL2 device takes a texture of this size.
const MAX_SIDE: f64 = 2048.0;
/// FigCraft's own limit where a stroke does not say one.
const MITER_LIMIT: f64 = 4.0;
/// Room between two shapes of the sheet.
const GAP: f64 = 16.0;

pub struct Drawing {
    /// The layer without its place, name and opacity, so that equal shapes are one picture.
    shape: Value,
    /// Design units the picture reaches over the box of the layer on every side, for a stroke that stands out of it.
    pub overhang: f64,
    /// Of the picture, in design units.
    pub size: [f64; 2],
    pub pixels: [u32; 2],
    /// The colour of a shape with one: its picture is white.
    pub tint: Option<[f32; 4]>,
}

impl Drawing {
    /// `None` when a UI node can be the shape, or when the layer shows no paint or a picture.
    pub fn of(layer: &Layer, document: &RawDocument) -> Result<Option<Self>> {
        let node = &layer.node;
        let Some(mut shape) = outline(node, document)? else {
            return Ok(None);
        };
        let mut fills = visible(&node.fills);
        let mut strokes = visible(&node.strokes);
        let has_picture = fills.iter().any(|fill| fill.image.is_some());
        if has_picture || fills.is_empty() && strokes.is_empty() {
            return Ok(None);
        }
        let overhang = overhang(node, !strokes.is_empty());
        let [width, height] = node.size();
        let size = [width, height].map(|side| side + 2.0 * overhang);
        let scale = SCALE.min(MAX_SIDE / size[0].max(size[1]));
        let tint = whiten(&mut fills, &mut strokes);
        shape.extend([
            ("type".into(), json!(node.type_name())),
            ("width".into(), json!(width)),
            ("height".into(), json!(height)),
            ("fills".into(), json!(fills)),
        ]);
        if let Some(stroke) = node.stroke.as_ref().filter(|_| !strokes.is_empty()) {
            shape.insert("strokes".into(), json!(strokes));
            shape.insert("stroke".into(), json!(stroke));
        }
        Ok(Some(Self {
            shape: shape.into(),
            overhang,
            size,
            pixels: size.map(|side| (side * scale).round().max(1.0) as u32),
            tint,
        }))
    }

    /// Hash of all that the picture shows.
    pub fn hash(&self) -> String {
        sha256_hex(format!("{} {} {:?}", self.shape, self.overhang, self.pixels).as_bytes())
    }

    /// A frame of the size of the picture, and the shape in it.
    fn on_sheet(&self, name: &str, id: u64, x: f64) -> [Value; 2] {
        let [width, height] = self.pixels.map(f64::from);
        let (sx, sy) = (width / self.size[0], height / self.size[1]);
        let frame = json!({
            "id": id, "name": name, "type": "frame", "parent": SHEET, "children": [id + 1], "fills": [], "clip": true,
            "transform": [1.0, 0.0, 0.0, 1.0, x, 0.0], "width": width, "height": height,
        });
        let mut shape = self.shape.clone();
        shape["id"] = json!(id + 1);
        shape["name"] = json!("Shape");
        shape["parent"] = json!(id);
        shape["transform"] = json!([sx, 0.0, 0.0, sy, self.overhang * sx, self.overhang * sy]);
        [frame, shape]
    }
}

fn outline(node: &RawNode, document: &RawDocument) -> Result<Option<Map<String, Value>>> {
    let outline = match node.type_name() {
        "vector" => {
            let shared = node.vector_ref.and_then(|at| document.vectors.get(at));
            let network = node.network.as_ref().or(shared);
            json!({"network": network.with_context(|| format!("vector {} has no outline", node.id))?})
        }
        "ellipse" if !is_circle(node) => json!({
            "start": node.start.unwrap_or_default(),
            "sweep": node.sweep.unwrap_or(TAU),
            "inner": node.inner.unwrap_or_default(),
        }),
        _ => return Ok(None),
    };
    Ok(outline.as_object().cloned())
}

/// An arc or a ring of one colour, which the runtime draws itself.
pub fn plain_arc(node: &RawNode) -> Option<(ArcSpec, [f32; 4])> {
    let arc = arc(node)?;
    let [paint] = visible(&node.fills).try_into().ok()?;
    let color = paint.solid()?;
    visible(&node.strokes).is_empty().then_some((arc, color))
}

/// `None` for all but a part of an ellipse and a ring.
fn arc(node: &RawNode) -> Option<ArcSpec> {
    let sweep = node.sweep.unwrap_or(TAU);
    let inner = node.inner.unwrap_or_default();
    let is_whole = sweep.abs() > TAU - 1e-6;
    if node.type_name() != "ellipse" || is_whole && inner == 0.0 {
        return None;
    }
    // One below 0 goes back from its start.
    let start = node.start.unwrap_or_default() + sweep.min(0.0);
    Some(ArcSpec {
        start: start as f32,
        sweep: sweep.abs().min(TAU) as f32,
        inner_radius: inner as f32,
    })
}

/// A round box is one.
fn is_circle(ellipse: &RawNode) -> bool {
    let [width, height] = ellipse.size();
    arc(ellipse).is_none() && (width - height).abs() < 0.01
}

fn visible(paints: &Option<Vec<RawFill>>) -> Vec<RawFill> {
    let paints = paints.iter().flatten();
    paints.filter(|paint| paint.visible).cloned().collect()
}

/// The point of a mitered corner reaches out further than the stroke is wide.
fn overhang(node: &RawNode, is_stroked: bool) -> f64 {
    let Some(stroke) = node.stroke.as_ref().filter(|_| is_stroked) else {
        return 0.0;
    };
    let has_points = node.type_name() == "vector" && stroke.join == "miter";
    let reach = if has_points {
        stroke.miter_limit.unwrap_or(MITER_LIMIT).max(1.0)
    } else {
        1.0
    };
    stroke.outset() * reach
}

/// Takes the colour out of a shape with a single solid paint.
fn whiten(fills: &mut [RawFill], strokes: &mut [RawFill]) -> Option<[f32; 4]> {
    let [paint] = (match (fills.len(), strokes.len()) {
        (1, 0) => fills,
        (0, 1) => strokes,
        _ => return None,
    }) else {
        return None;
    };
    let color = paint.solid()?;
    paint.color = Some(RawColor::WHITE);
    paint.opacity = 1.0;
    Some(color)
}

const SHEET: u64 = 1;

/// Writes the picture of every drawing to `<name>.png` in `out`.
pub fn draw(drawings: &BTreeMap<&str, &Drawing>, out: &Path) -> Result<()> {
    if drawings.is_empty() {
        return Ok(());
    }
    let folder = tempfile::tempdir()?;
    let sheet = folder.path().join("sheet.figcraft");
    write_sheet(drawings, &sheet)?;
    let answer = Command::new(figcraft_cli())
        .arg("export")
        .arg(&sheet)
        .arg("--out")
        .arg(out)
        .args(["--format", "png", "--no-system-fonts"])
        .output()
        .with_context(|| {
            format!(
                "{} vectors and arcs need figcraft-cli to draw them: is it installed?",
                drawings.len()
            )
        })?;
    ensure!(
        answer.status.success(),
        "figcraft-cli drew no vectors: {}",
        String::from_utf8_lossy(&answer.stderr).trim()
    );
    for (name, drawing) in drawings {
        let file = out.join(format!("{name}.png"));
        let drawn = image::image_dimensions(&file)
            .with_context(|| format!("figcraft-cli did not draw {}", file.display()))?;
        ensure!(
            drawn == drawing.pixels.into(),
            "figcraft-cli drew {} at {drawn:?} pixels, not {:?}",
            file.display(),
            drawing.pixels
        );
    }
    Ok(())
}

fn write_sheet(drawings: &BTreeMap<&str, &Drawing>, path: &Path) -> Result<()> {
    let mut nodes = Map::new();
    let mut frames = Vec::new();
    let mut x = 0.0;
    for (index, (name, drawing)) in drawings.iter().enumerate() {
        let id = SHEET + 1 + 2 * index as u64;
        let [frame, shape] = drawing.on_sheet(name, id, x);
        nodes.insert(id.to_string(), frame);
        nodes.insert((id + 1).to_string(), shape);
        frames.push(id);
        x += f64::from(drawing.pixels[0]) + GAP;
    }
    let page = json!({
        "id": SHEET, "name": "Sheet", "type": "page", "children": frames, "width": 0.0, "height": 0.0,
    });
    nodes.insert(SHEET.to_string(), page);
    let next_id = SHEET + 1 + 2 * drawings.len() as u64;
    let document = json!({
        "format": FORMAT, "version": VERSION, "name": "sheet", "pages": [SHEET], "current_page": SHEET,
        "next_id": next_id, "nodes": nodes, "vectors": [], "styles": [], "imageIndex": [],
        "variables": {"collections": [], "variables": []},
    });
    let mut zip = ZipWriter::new(File::create(path)?);
    let stored = SimpleFileOptions::default().compression_method(CompressionMethod::Stored);
    zip.start_file("document.json", stored)?;
    zip.write_all(document.to_string().as_bytes())?;
    zip.finish()?;
    Ok(())
}
