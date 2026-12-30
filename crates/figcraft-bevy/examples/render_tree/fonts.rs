//! Loads the font files a tree needs, found by family name.

use std::collections::BTreeSet;
use std::env;
use std::fs;
use std::path::{Path, PathBuf};

use bevy::prelude::*;
use bevy::text::Font;
use figcraft_bevy::schema::{UiNode, UiTree};

/// Below the home folder first, as an installed font of the user wins.
const HOME_FOLDERS: [&str; 2] = ["Library/Fonts", ".local/share/fonts"];
const FOLDERS: [&str; 4] = [
    "/Library/Fonts",
    "/System/Library/Fonts",
    "/usr/share/fonts",
    "C:/Windows/Fonts",
];

/// Fonts for the families of `tree`, from `folder` or else from the fonts of the system. They stay
/// loaded as long as the handles live. The text of a family without a file does not show.
pub fn load(world: &mut World, tree: &UiTree, folder: Option<&Path>) -> Result<Vec<Handle<Font>>> {
    let folders = folder.map_or_else(system_folders, |folder| vec![folder.into()]);
    let mut handles = Vec::new();
    for family in families(tree) {
        let files = files_of(&family, &folders);
        if files.is_empty() {
            eprintln!("no font file for `{family}` in {folders:?}: its text does not show");
        }
        for file in files {
            let font = Font::from_bytes(fs::read(&file)?);
            handles.push(world.resource_mut::<Assets<Font>>().add(font));
            println!("{family}: {}", file.display());
        }
    }
    Ok(handles)
}

fn system_folders() -> Vec<PathBuf> {
    let home = env::home_dir().unwrap_or_default();
    let of_user = HOME_FOLDERS.map(|folder| home.join(folder));
    of_user.into_iter().chain(FOLDERS.map(Into::into)).collect()
}

fn families(tree: &UiTree) -> BTreeSet<String> {
    let mut families = BTreeSet::new();
    let mut open: Vec<&UiNode> = tree.variants.iter().map(|variant| &variant.root).collect();
    open.push(&tree.root);
    while let Some(node) = open.pop() {
        if let Some(text) = &node.text {
            families.insert(text.style.font_family.clone());
        }
        open.extend(&node.children);
    }
    families
}

/// The files of the first folder that has some: `Baloo 2` is `Baloo2-Bold.ttf`, `Baloo2[wght].ttf`.
fn files_of(family: &str, folders: &[PathBuf]) -> Vec<PathBuf> {
    let family = plain(family);
    let is_of_family = |path: &PathBuf| {
        let extension = path.extension().and_then(|it| it.to_str()).unwrap_or("");
        let stem = path.file_stem().and_then(|it| it.to_str()).unwrap_or("");
        let name = stem.split(['-', '[']).next().unwrap_or("");
        ["ttf", "otf"].contains(&extension) && plain(name) == family
    };
    let files = folders.iter().map(|folder| {
        let entries = fs::read_dir(folder).into_iter().flatten().flatten();
        let mut files: Vec<_> = entries.map(|it| it.path()).filter(is_of_family).collect();
        files.sort();
        files
    });
    files
        .into_iter()
        .find(|files| !files.is_empty())
        .unwrap_or_default()
}

fn plain(name: &str) -> String {
    let letters = name.chars().filter(|it| it.is_alphanumeric());
    letters.flat_map(char::to_lowercase).collect()
}
