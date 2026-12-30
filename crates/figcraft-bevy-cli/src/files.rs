//! Files on disk, and the hashes that name them.

use std::fs;
use std::path::{Component, Path};

use anyhow::{Context, Result};
use sha2::{Digest, Sha256};

pub fn sha256_hex(bytes: &[u8]) -> String {
    Sha256::digest(bytes)
        .iter()
        .map(|byte| format!("{byte:02x}"))
        .collect()
}

pub fn create_dir(path: &Path) -> Result<()> {
    fs::create_dir_all(path).with_context(|| format!("cannot create {}", path.display()))
}

pub fn write(path: &Path, bytes: &[u8]) -> Result<()> {
    fs::write(path, bytes).with_context(|| format!("cannot write {}", path.display()))
}

/// Leaves a file that holds these bytes already alone, so that nothing that watches it runs again.
pub fn write_if_changed(path: &Path, bytes: &[u8]) -> Result<bool> {
    if fs::read(path).is_ok_and(|current| current == bytes) {
        return Ok(false);
    }
    write(path, bytes)?;
    Ok(true)
}

/// What goes before the name of a file in `to` to reach it from the folder `from`: `../sprites/`. Both have to exist.
pub fn way_between(from: &Path, to: &Path) -> Result<String> {
    let [from, to] = [from, to].map(|path| {
        path.canonicalize()
            .with_context(|| format!("cannot find {}", path.display()))
    });
    let (from, to) = (from?, to?);
    let shared = from
        .components()
        .zip(to.components())
        .take_while(|(a, b)| a == b)
        .count();
    let up = from.components().skip(shared).map(|_| "..".to_string());
    let down = to.components().skip(shared).map(name_of);
    Ok(up.chain(down).map(|part| part + "/").collect())
}

fn name_of(part: Component) -> String {
    part.as_os_str().to_string_lossy().into_owned()
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn the_way_leads_over_the_folder_both_share() {
        let root = tempfile::tempdir().unwrap();
        let [layout, sprites] = ["ui/layout", "ui/sprites"].map(|path| root.path().join(path));
        create_dir(&layout).unwrap();
        create_dir(&sprites).unwrap();
        assert_eq!(way_between(&layout, &sprites).unwrap(), "../sprites/");
        assert_eq!(way_between(&layout, &layout).unwrap(), "");
        assert_eq!(way_between(root.path(), &layout).unwrap(), "ui/layout/");
    }

    #[test]
    fn a_file_with_the_same_bytes_is_left_alone() {
        let root = tempfile::tempdir().unwrap();
        let file = root.path().join("a.json");
        assert!(write_if_changed(&file, b"1").unwrap());
        assert!(!write_if_changed(&file, b"1").unwrap());
        assert!(write_if_changed(&file, b"2").unwrap());
    }
}
