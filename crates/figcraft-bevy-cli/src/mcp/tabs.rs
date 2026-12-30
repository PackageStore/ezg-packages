//! Finds the tab of the running app that a file stands for.

use std::fmt::{self, Display, Formatter};
use std::io::{BufRead, Write};
use std::path::Path;

use anyhow::{Context, Result, bail};
use serde::Deserialize;
use serde_json::json;

use super::{RpcStream, text_of};
use crate::archive::FigCraftArchive;

/// What the app answers when no tab has the path of a call's `document`.
const NOT_OPEN: &str = "no open document";

/// One entry of `doc.list`, which keeps the paths of the files from agents.
#[derive(Debug, Clone, PartialEq, Deserialize)]
pub struct Tab {
    pub id: u64,
    pub name: String,
    /// In front in the app.
    pub active: bool,
}

impl Display for Tab {
    fn fmt(&self, f: &mut Formatter) -> fmt::Result {
        let front = if self.active { " (active)" } else { "" };
        write!(f, "{} {:?}{front}", self.id, self.name)
    }
}

/// The tab `wanted` names, an id or a name.
pub(super) fn named<R: BufRead, W: Write>(rpc: &mut RpcStream<R, W>, wanted: &str) -> Result<Tab> {
    let tabs = list(rpc)?;
    let tab = pick_named(&tabs, wanted).cloned();
    tab.with_context(|| no_single_tab(&format!("{wanted:?}"), &tabs))
}

/// The tab with the name the file at `path` keeps inside, else the one that fits the name of the file. `None` when
/// the app has the file itself open.
pub(super) fn of_file<R: BufRead, W: Write>(
    rpc: &mut RpcStream<R, W>,
    path: &str,
) -> Result<Option<Tab>> {
    let by_path = json!({"command": "doc.list", "document": path});
    match rpc.call_tool("run_command", by_path) {
        Ok(_) => return Ok(None),
        Err(error) if !error.to_string().contains(NOT_OPEN) => return Err(error),
        Err(_) => {}
    }
    let stem = Path::new(path)
        .file_stem()
        .context("the file has no name")?;
    // The design comes from the tab: a file that does not open only has no name to give.
    let archive = FigCraftArchive::open(Path::new(path)).ok();
    let name = archive.map(|archive| archive.document.name);
    let tabs = list(rpc)?;
    match pick_of_file(&tabs, name.as_deref(), &stem.to_string_lossy()) {
        Some(tab) => Ok(Some(tab.clone())),
        None => bail!(no_single_tab(path, &tabs)),
    }
}

fn list<R: BufRead, W: Write>(rpc: &mut RpcStream<R, W>) -> Result<Vec<Tab>> {
    let answer = rpc.call_tool("run_command", json!({"command": "doc.list"}))?;
    serde_json::from_str(&text_of(&answer)).context("doc.list: the answer is no list of tabs")
}

/// By id, by the whole name, or by a part of the name.
fn pick_named<'a>(tabs: &'a [Tab], wanted: &str) -> Option<&'a Tab> {
    only(tabs, |tab| tab.id.to_string() == wanted)
        .or_else(|| only(tabs, |tab| tab.name == wanted))
        .or_else(|| only(tabs, |tab| tab.name.contains(wanted)))
}

/// By the `name` inside the file, which its tab shows, else by the `stem`: the whole name, or its start. The active
/// tab counts only among those: another one is another design.
fn pick_of_file<'a>(tabs: &'a [Tab], name: Option<&str>, stem: &str) -> Option<&'a Tab> {
    let has_name = |tab: &Tab| name == Some(tab.name.as_str());
    if tabs.iter().any(has_name) {
        return only(tabs, has_name).or_else(|| only(tabs, |tab| has_name(tab) && tab.active));
    }
    let fits = |tab: &Tab| tab.name.starts_with(stem);
    only(tabs, |tab| tab.name == stem)
        .or_else(|| only(tabs, fits))
        .or_else(|| only(tabs, |tab| fits(tab) && tab.active))
}

fn only(tabs: &[Tab], fits: impl Fn(&Tab) -> bool) -> Option<&Tab> {
    let mut fitting = tabs.iter().filter(|tab| fits(tab));
    let first = fitting.next()?;
    fitting.next().is_none().then_some(first)
}

fn no_single_tab(wanted: &str, tabs: &[Tab]) -> String {
    let open: String = tabs.iter().map(|tab| format!("\n  {tab}")).collect();
    format!("no single open tab fits {wanted}: give --document <id> of one of these{open}")
}

#[cfg(test)]
mod tests {
    use super::*;

    /// Five tabs of one app, three of them of one design. `active` is the id of the one in front.
    fn tabs(active: u64) -> Vec<Tab> {
        let tab = |(id, name): (u64, &str)| json!({"id": id, "index": 0, "name": name, "dirty": true, "active": id == active});
        let all = [
            (5, "V7.new"),
            (4, "shop-ui-polish01"),
            (7, "t005"),
            (1, "shop-ui.live"),
            (8, "shop-ui-polish02-doc8"),
        ];
        serde_json::from_value(all.map(tab).into()).unwrap()
    }

    fn id(tab: Option<&Tab>) -> Option<u64> {
        tab.map(|tab| tab.id)
    }

    #[test]
    fn a_tab_is_named_by_id_then_name_then_a_part_only_it_has() {
        let mut tabs = tabs(5);
        assert_eq!(id(pick_named(&tabs, "8")), Some(8));
        assert_eq!(id(pick_named(&tabs, "5")), Some(5), "the id, not t005");
        assert_eq!(id(pick_named(&tabs, "shop-ui.live")), Some(1));
        assert_eq!(id(pick_named(&tabs, "polish02")), Some(8));
        assert_eq!(id(pick_named(&tabs, "shop-ui")), None, "three tabs have it");
        assert_eq!(id(pick_named(&tabs, "menu")), None);
        tabs[0].name = "shop-ui".to_string();
        assert_eq!(id(pick_named(&tabs, "shop-ui")), Some(5));
    }

    #[test]
    fn a_file_finds_the_only_tab_its_name_starts() {
        let mut tabs = tabs(5);
        assert_eq!(id(pick_of_file(&tabs, None, "shop-ui-polish02")), Some(8));
        assert_eq!(
            id(pick_of_file(&tabs, None, "polish02")),
            None,
            "not the start"
        );
        tabs[2].name = "shop-ui".to_string();
        assert_eq!(
            id(pick_of_file(&tabs, None, "shop-ui")),
            Some(7),
            "the whole name"
        );
    }

    #[test]
    fn the_active_tab_decides_only_among_those_that_fit() {
        assert_eq!(id(pick_of_file(&tabs(8), None, "shop-ui")), Some(8));
        assert_eq!(id(pick_of_file(&tabs(5), None, "shop-ui")), None);
        assert_eq!(id(pick_of_file(&tabs(8), None, "menu")), None);
    }

    #[test]
    fn the_name_inside_the_file_comes_before_the_name_of_the_file() {
        let inside = Some("shop-ui-polish02-doc8");
        for active in [5, 4, 1, 8] {
            let tabs = tabs(active);
            assert_eq!(id(pick_of_file(&tabs, inside, "shop-ui")), Some(8));
            assert_eq!(id(pick_of_file(&tabs, inside, "menu")), Some(8));
        }
        let closed = Some("shop-ui-polish03");
        assert_eq!(id(pick_of_file(&tabs(4), closed, "shop-ui")), Some(4));
    }

    #[test]
    fn of_two_tabs_with_the_name_inside_only_the_active_one_counts() {
        let twins = |active| {
            let mut tabs = tabs(active);
            tabs[0].name = "shop-ui-polish02-doc8".to_string();
            tabs
        };
        let picked = |active| {
            let tabs = twins(active);
            id(pick_of_file(
                &tabs,
                Some("shop-ui-polish02-doc8"),
                "shop-ui",
            ))
        };
        assert_eq!(picked(5), Some(5));
        assert_eq!(picked(8), Some(8));
        assert_eq!(picked(4), None, "in front, but not of that name");
    }
}
