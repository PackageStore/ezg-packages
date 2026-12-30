//! Reads a `.figcraft` file: a ZIP of `document.json` and the pictures under `images/<sha256>`.

use std::collections::BTreeSet;
use std::fs;
use std::io::{Cursor, Read};
use std::path::Path;
use std::sync::Arc;

use anyhow::{Context, Result, bail};
use zip::ZipArchive;

use crate::raw::{NodeId, RawDocument, RawFill, RawNode};

pub(crate) const FORMAT: &str = "figcraft";
pub(crate) const VERSION: u32 = 1;

/// A screen, a component or any other layer that stands on a page or in one of its sections.
#[derive(Debug, Clone, PartialEq)]
pub struct RootLayer {
    pub id: NodeId,
    pub name: String,
    pub page: String,
    pub section: Option<String>,
}

type Zip = ZipArchive<Cursor<Arc<[u8]>>>;

pub struct FigCraftArchive {
    zip: Zip,
    pub document: RawDocument,
}

impl FigCraftArchive {
    pub fn open(path: &Path) -> Result<Self> {
        let bytes = fs::read(path).with_context(|| format!("cannot read {}", path.display()))?;
        Self::from_bytes(bytes).with_context(|| format!("cannot open {}", path.display()))
    }

    pub fn from_bytes(bytes: Vec<u8>) -> Result<Self> {
        let mut zip =
            ZipArchive::new(Cursor::new(Arc::from(bytes))).context("not a ZIP archive")?;
        let json = read_entry(&mut zip, "document.json")?;
        let document: RawDocument =
            serde_json::from_slice(&json).context("document.json does not parse")?;
        if document.format != FORMAT || document.version != VERSION {
            bail!(
                "format {:?} version {} is not {FORMAT:?} version {VERSION}",
                document.format,
                document.version
            );
        }
        Ok(Self { zip, document })
    }

    pub fn image_bytes(&self, hash: &str) -> Result<Vec<u8>> {
        // Reading moves the cursor of an archive. A clone has its own and shares the bytes and the directory.
        read_entry(&mut self.zip.clone(), &format!("images/{hash}"))
    }
}

fn read_entry(zip: &mut Zip, name: &str) -> Result<Vec<u8>> {
    let mut entry = zip
        .by_name(name)
        .with_context(|| format!("{name} is not in the archive"))?;
    let mut bytes = Vec::with_capacity(entry.size() as usize);
    entry
        .read_to_end(&mut bytes)
        .with_context(|| format!("cannot unpack {name}"))?;
    Ok(bytes)
}

impl RawDocument {
    /// The top layers of every page, with sections opened.
    pub fn roots(&self) -> Result<Vec<RootLayer>> {
        let mut roots = Vec::new();
        for page_id in &self.pages {
            let page = self.node(*page_id)?;
            for id in &page.children {
                let node = self.resolve(*id)?;
                if node.type_name() != "section" {
                    roots.push(root(&node, page, None));
                    continue;
                }
                for child in &node.children {
                    roots.push(root(
                        &self.resolve(*child)?,
                        page,
                        Some(node.name().to_string()),
                    ));
                }
            }
        }
        Ok(roots)
    }

    pub fn nodes_of_type(&self, type_name: &str) -> impl Iterator<Item = &RawNode> {
        self.nodes
            .values()
            .filter(move |node| node.type_name() == type_name)
    }

    /// Every image fill as it is stored. A mirror without fills of its own shows a fill of its source.
    pub fn image_fills(&self) -> impl Iterator<Item = &RawFill> {
        self.nodes
            .values()
            .flat_map(|node| node.fills.iter().flatten())
            .filter(|fill| fill.image.is_some())
    }

    pub fn image_hashes(&self) -> BTreeSet<&str> {
        self.image_fills()
            .filter_map(|fill| fill.image.as_deref())
            .collect()
    }
}

fn root(node: &RawNode, page: &RawNode, section: Option<String>) -> RootLayer {
    RootLayer {
        id: node.id,
        name: node.name().to_string(),
        page: page.name().to_string(),
        section,
    }
}
